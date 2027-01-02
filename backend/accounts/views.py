import datetime
from django.utils import timezone
from rest_framework import permissions, status, viewsets
from rest_framework.response import Response
from rest_framework.views import APIView
from django.db.models import Q, Count
from django.db.models.functions import TruncDate
from django.core.exceptions import ValidationError
from .models import OTP, User, PrivacyPolicy, Profile, Experience, Education, Company, CompanyMember, JobOpening, JobApplication, RFP, RFPInterest, JobPostPlan, CompanySubscription, Notification, Message, PortfolioProject, CompanyReview, FreelancerReview, CompanyFAQ, CompanyMedia, UserActivityLog, FeedPost, FeedPostMedia, FeedComment, Connection, CompanyFollow
from .serializers import (
    SendOTPSerializer, VerifyOTPSerializer, RegisterUserSerializer, 
    PrivacyPolicySerializer, UserSerializer, ProfileSerializer,
    ExperienceSerializer, EducationSerializer, CompanySerializer,
    UserSearchSerializer, JobOpeningSerializer, JobApplicationSerializer,
    RFPSerializer, RFPInterestSerializer, JobPostPlanSerializer, CompanySubscriptionSerializer, NotificationSerializer, MessageSerializer,
    PortfolioProjectSerializer, PublicCompanySerializer, CompanyReviewSerializer, FreelancerReviewSerializer, CompanyFAQSerializer, CompanyMediaSerializer,
    UserActivityLogSerializer, FeedPostSerializer, FeedCommentSerializer,
    ConnectionSerializer, CompanyFollowSerializer
)
from .utils import (
    get_user_company_role,
    can_manage_company_roles,
    can_assign_super_admin,
    can_manage_company_profile,
    can_manage_company_hr,
    can_manage_company_accounting,
    can_manage_company_rfp,
    log_user_activity
)


class SendOTPView(APIView):
    permission_classes = [permissions.AllowAny]
    def post(self, request):
        email = (request.data.get('email') or '').strip().lower()
        if email and User.objects.filter(email__iexact=email).exists():
            return Response(
                {"email": ["An account with this email address already exists. Please login instead."]},
                status=status.HTTP_400_BAD_REQUEST
            )
        serializer = SendOTPSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({"message": "OTP sent successfully"}, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class VerifyOTPView(APIView):
    permission_classes = [permissions.AllowAny]
    def post(self, request):
        serializer = VerifyOTPSerializer(data=request.data)
        if serializer.is_valid():
            return Response({"message": "OTP verified successfully"}, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class RegisterUserView(APIView):
    permission_classes = [permissions.AllowAny]
    def post(self, request):
        serializer = RegisterUserSerializer(data=request.data)
        if serializer.is_valid():
            user = serializer.save()
            from rest_framework_simplejwt.tokens import RefreshToken
            refresh = RefreshToken.for_user(user)
            return Response({
                "message": "User registered successfully",
                "tokens": {
                    "access": str(refresh.access_token),
                    "refresh": str(refresh),
                },
                "user": {
                    "id": user.id,
                    "email": user.email,
                    "first_name": user.first_name,
                    "last_name": user.last_name,
                }
            }, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class GoogleLoginView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        from google.oauth2 import id_token
        from google.auth.transport import requests as google_requests
        from rest_framework_simplejwt.tokens import RefreshToken
        import os

        credential = request.data.get('credential')
        if not credential:
            return Response({"error": "Google credential is required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            client_id = os.environ.get('GOOGLE_CLIENT_ID', '')
            id_info = id_token.verify_oauth2_token(
                credential,
                google_requests.Request(),
                client_id
            )
        except ValueError as e:
            return Response({"error": f"Invalid Google token: {str(e)}"}, status=status.HTTP_400_BAD_REQUEST)

        email = id_info.get('email')
        first_name = id_info.get('given_name', '')
        last_name = id_info.get('family_name', '')

        if not email:
            return Response({"error": "Google account has no email"}, status=status.HTTP_400_BAD_REQUEST)

        # Get or create user
        user, created = User.objects.get_or_create(
            email=email,
            defaults={
                'first_name': first_name,
                'last_name': last_name,
                'accepted_privacy_policy': True,
            }
        )

        # Ensure profile exists (signal handles it on create, but be safe)
        Profile.objects.get_or_create(user=user)

        # Update name if user already existed and name was empty
        if not created and (not user.first_name or not user.last_name):
            user.first_name = user.first_name or first_name
            user.last_name = user.last_name or last_name
            user.save()

        # Issue JWT tokens
        refresh = RefreshToken.for_user(user)
        return Response({
            "tokens": {
                "access": str(refresh.access_token),
                "refresh": str(refresh),
            },
            "user": {
                "id": user.id,
                "email": user.email,
                "first_name": user.first_name,
                "last_name": user.last_name,
            },
            "needs_password": not user.password or user.password == '' or user.password.startswith('!') or not user.has_usable_password()
        }, status=status.HTTP_200_OK)


class SetPasswordView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        password = request.data.get('password')
        if not password:
            return Response({"error": "Password is required"}, status=status.HTTP_400_BAD_REQUEST)
        
        user = request.user
        user.set_password(password)
        user.save()
        return Response({"success": "Password set successfully"}, status=status.HTTP_200_OK)


class ForgotPasswordSendOTPView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        email = request.data.get('email')
        if not email:
            return Response({"error": "Email is required"}, status=status.HTTP_400_BAD_REQUEST)
        
        # Verify user exists
        if not User.objects.filter(email=email).exists():
            return Response({"error": "No account is registered with this email address."}, status=status.HTTP_404_NOT_FOUND)
        
        serializer = SendOTPSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({"message": "Password reset OTP sent successfully"}, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class ResetPasswordWithOTPView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        email = request.data.get('email')
        otp_code = request.data.get('otp')
        password = request.data.get('password')

        if not email or not otp_code or not password:
            return Response({"error": "Email, OTP, and password are required"}, status=status.HTTP_400_BAD_REQUEST)
        
        # Verify user exists
        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            return Response({"error": "No user found with this email"}, status=status.HTTP_404_NOT_FOUND)

        # Find the OTP - it's already been verified in step 2, so look for is_verified=True
        otp_instance = OTP.objects.filter(email=email, otp=otp_code, is_verified=True).order_by('-created_at').first()
        if not otp_instance or not otp_instance.is_valid():
            return Response({"error": "Invalid or expired OTP"}, status=status.HTTP_400_BAD_REQUEST)

        # Update user password
        user.set_password(password)
        user.save()

        return Response({"message": "Password reset successfully"}, status=status.HTTP_200_OK)


class PrivacyPolicyView(APIView):
    permission_classes = [permissions.AllowAny]
    def get(self, request):
        policy = PrivacyPolicy.objects.first()
        serializer = PrivacyPolicySerializer(policy)
        return Response(serializer.data)
    
    def post(self, request):
        if not request.user.is_staff:
            return Response({"detail": "Not allowed"}, status=status.HTTP_403_FORBIDDEN)
        policy = PrivacyPolicy.objects.first()
        if policy:
            serializer = PrivacyPolicySerializer(policy, data=request.data)
        else:
            serializer = PrivacyPolicySerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class UserProfileView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        user = request.user
        user.last_login = timezone.now()
        user.save(update_fields=['last_login'])
        serializer = UserSerializer(user)
        return Response(serializer.data)

    def patch(self, request):
        try:
            user = request.user
            # Ensure profile exists
            profile, created = Profile.objects.get_or_create(user=user)
            
            # Update user fields if provided
            if 'first_name' in request.data:
                user.first_name = request.data['first_name']
            if 'last_name' in request.data:
                user.last_name = request.data['last_name']
            user.save()

            # Update profile fields
            serializer = ProfileSerializer(profile, data=request.data, partial=True)
            if serializer.is_valid():
                serializer.save()
                log_user_activity(request, user, "PROFILE_UPDATE", "Updated personal profile")
                return Response(UserSerializer(user).data)
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class ExperienceViewSet(viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = ExperienceSerializer

    def get_queryset(self):
        profile, created = Profile.objects.get_or_create(user=self.request.user)
        return Experience.objects.filter(profile=profile)

    def perform_create(self, serializer):
        profile, created = Profile.objects.get_or_create(user=self.request.user)
        serializer.save(profile=profile)


class EducationViewSet(viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = EducationSerializer

    def get_queryset(self):
        profile, created = Profile.objects.get_or_create(user=self.request.user)
        return Education.objects.filter(profile=profile)

    def perform_create(self, serializer):
        profile, created = Profile.objects.get_or_create(user=self.request.user)
        serializer.save(profile=profile)


class PortfolioProjectViewSet(viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = PortfolioProjectSerializer

    def get_queryset(self):
        profile, created = Profile.objects.get_or_create(user=self.request.user)
        return PortfolioProject.objects.filter(profile=profile)

    def perform_create(self, serializer):
        profile, created = Profile.objects.get_or_create(user=self.request.user)
        serializer.save(profile=profile)


from rest_framework.decorators import action

class CompanyViewSet(viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = CompanySerializer

    def get_queryset(self):
        queryset = Company.objects.all()
        search = self.request.query_params.get('search')
        if search:
            queryset = queryset.filter(name__icontains=search)
        return queryset

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['request'] = self.request
        return context

    def perform_create(self, serializer):
        company = serializer.save(creator=self.request.user)
        company.members.add(self.request.user)

    def perform_update(self, serializer):
        company = self.get_object()
        if not can_manage_company_profile(self.request.user, company):
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied("Only Super Admin or Admin can edit company profile.")
        company = serializer.save()
        log_user_activity(self.request, self.request.user, "PROFILE_UPDATE", f"Updated company profile: {company.name}")

    @action(detail=False, methods=['get'], url_path='my-companies')
    def my_companies(self, request):
        """Returns companies created by or associated with the current user."""
        companies = Company.objects.filter(
            Q(creator=request.user) | Q(members=request.user) | Q(company_members__user=request.user)
        ).distinct()
        serializer = self.get_serializer(companies, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=['post'])
    def attach_user(self, request, pk=None):
        company = self.get_object()
        user_id = request.data.get('user_id')
        access_role = request.data.get('access_role', 'user')
        position = request.data.get('position', '')

        is_self_join = user_id and str(user_id) == str(request.user.id)
        if is_self_join:
            access_role = 'user'  # Enforce employee role for self-joining
        elif not can_manage_company_roles(request.user, company):
            return Response({"error": "Only Super Admin and Admin can manage team roles."}, status=status.HTTP_403_FORBIDDEN)

        if access_role == 'super_admin' and not can_assign_super_admin(request.user, company):
            return Response({"error": "Only Super Admin can assign the Super Admin role."}, status=status.HTTP_403_FORBIDDEN)
        
        if not user_id:
            return Response({"error": "user_id is required"}, status=status.HTTP_400_BAD_REQUEST)
        try:
            user = User.objects.get(id=user_id)
            CompanyMember.objects.update_or_create(
                company=company, user=user,
                defaults={'access_role': access_role, 'position': position}
            )
            company.members.add(user)
            return Response({"message": "User attached successfully"}, status=status.HTTP_200_OK)
        except User.DoesNotExist:
            return Response({"error": "User not found"}, status=status.HTTP_404_NOT_FOUND)

    @action(detail=True, methods=['post'], permission_classes=[permissions.IsAuthenticated])
    def join(self, request, pk=None):
        """Allows an authenticated user to self-join a company."""
        company = self.get_object()
        CompanyMember.objects.update_or_create(
            company=company, user=request.user,
            defaults={'access_role': 'user'}
        )
        company.members.add(request.user)
        return Response({"message": "Successfully joined company"}, status=status.HTTP_200_OK)

    @action(detail=True, methods=['post'], permission_classes=[permissions.IsAuthenticated])
    def leave(self, request, pk=None):
        """Allows an authenticated user to leave a company."""
        company = self.get_object()
        if request.user.id == company.creator_id:
            return Response({"error": "Company creator cannot leave their own company."}, status=status.HTTP_400_BAD_REQUEST)
        CompanyMember.objects.filter(company=company, user=request.user).delete()
        company.members.remove(request.user)
        return Response({"message": "Successfully left company"}, status=status.HTTP_200_OK)

    @action(detail=True, methods=['post'])
    def detach_user(self, request, pk=None):
        company = self.get_object()
        user_id = request.data.get('user_id')
        is_self_leave = user_id and str(user_id) == str(request.user.id)

        if not is_self_leave and not can_manage_company_roles(request.user, company):
            return Response({"error": "Only Super Admin and Admin can remove team members."}, status=status.HTTP_403_FORBIDDEN)
        if not user_id:
            return Response({"error": "user_id is required"}, status=status.HTTP_400_BAD_REQUEST)
        try:
            user = User.objects.get(id=user_id)
            if user.id == company.creator_id:
                return Response({"error": "Company creator cannot leave or be removed from their company."}, status=status.HTTP_400_BAD_REQUEST)
            target_role = get_user_company_role(user, company)
            if not is_self_leave and (target_role == 'super_admin' or user.id == company.creator_id) and not can_assign_super_admin(request.user, company):
                return Response({"error": "Admins cannot remove a Super Admin or Company Owner."}, status=status.HTTP_403_FORBIDDEN)
            CompanyMember.objects.filter(company=company, user=user).delete()
            company.members.remove(user)
            return Response({"message": "User detached successfully"}, status=status.HTTP_200_OK)
        except User.DoesNotExist:
            return Response({"error": "User not found"}, status=status.HTTP_404_NOT_FOUND)

    @action(detail=True, methods=['patch'])
    def update_member(self, request, pk=None):
        company = self.get_object()
        if not can_manage_company_roles(request.user, company):
            return Response({"error": "Only Super Admin and Admin can edit member roles."}, status=status.HTTP_403_FORBIDDEN)
        user_id = request.data.get('user_id')
        if not user_id:
            return Response({"error": "user_id is required"}, status=status.HTTP_400_BAD_REQUEST)
            
        try:
            member = CompanyMember.objects.get(company=company, user_id=user_id)
            new_role = request.data.get('access_role')
            if new_role == 'super_admin' and not can_assign_super_admin(request.user, company):
                return Response({"error": "Only Super Admin can assign the Super Admin role."}, status=status.HTTP_403_FORBIDDEN)
            if (member.access_role == 'super_admin' or member.user_id == company.creator_id) and not can_assign_super_admin(request.user, company):
                return Response({"error": "Admins cannot edit a Super Admin or Company Owner."}, status=status.HTTP_403_FORBIDDEN)

            if 'access_role' in request.data:
                member.access_role = request.data['access_role']
            if 'position' in request.data:
                member.position = request.data['position']
            member.save()
            return Response({"message": "Member updated successfully"}, status=status.HTTP_200_OK)
        except CompanyMember.DoesNotExist:
            return Response({"error": "Member not found in company"}, status=status.HTTP_404_NOT_FOUND)

    @action(detail=True, methods=['post'])
    def subscribe_plan(self, request, pk=None):
        """Activate a job posting plan for this company (test mode — no payment)."""
        company = self.get_object()
        if not can_manage_company_accounting(request.user, company):
            return Response({"error": "Only Super Admin, Admin, or Accountant can manage subscriptions."}, status=status.HTTP_403_FORBIDDEN)

        plan_id = request.data.get('plan_id')
        if not plan_id:
            return Response({"error": "plan_id is required."}, status=status.HTTP_400_BAD_REQUEST)

        try:
            plan = JobPostPlan.objects.get(id=plan_id, is_active=True)
        except JobPostPlan.DoesNotExist:
            return Response({"error": "Plan not found or inactive."}, status=status.HTTP_404_NOT_FOUND)

        # Deactivate any existing active subscription
        CompanySubscription.objects.filter(company=company, is_active=True).update(is_active=False)

        # Create new subscription
        subscription = CompanySubscription.objects.create(
            company=company,
            plan=plan,
            is_active=True
        )

        serializer = CompanySubscriptionSerializer(subscription)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['get'])
    def subscription_status(self, request, pk=None):
        """Get the current active subscription for this company."""
        company = self.get_object()
        subscription = CompanySubscription.objects.filter(company=company, is_active=True).select_related('plan').first()
        if not subscription:
            return Response({"subscription": None, "has_subscription": False})
        serializer = CompanySubscriptionSerializer(subscription)
        return Response({"subscription": serializer.data, "has_subscription": True})

    @action(detail=True, methods=['get'])
    def admin_flag_clarifications(self, request, pk=None):
        company = self.get_object()
        if not can_manage_company_hr(request.user, company):
            return Response({"error": "Only Company Owner, Admins, or HR Managers can view flag clarifications."}, status=status.HTTP_403_FORBIDDEN)
        
        company_user_ids = set(CompanyMember.objects.filter(company=company, access_role__in=['super_admin', 'admin', 'hr']).values_list('user_id', flat=True))
        if company.creator_id:
            company_user_ids.add(company.creator_id)
        
        admin_ids = set(User.objects.filter(Q(is_staff=True) | Q(is_superuser=True)).values_list('id', flat=True))
        primary_admin = User.objects.filter(Q(is_staff=True) | Q(is_superuser=True)).first()

        flagged_jobs = JobOpening.objects.filter(company=company, is_flagged=True)
        flagged_rfps = RFP.objects.filter(company=company, is_flagged=True)
        company_reviews = CompanyReview.objects.filter(company=company, is_flagged=True)

        items_data = []

        def process_items(queryset, item_type):
            for item in queryset:
                item_title = getattr(item, 'title', None) or f"{company.name} Review"
                custom_id = getattr(item, 'job_id', None) or getattr(item, 'rfp_id', None) or getattr(item, 'review_id', None)
                
                messages = Message.objects.filter(
                    Q(company=company) |
                    (Q(sender_id__in=admin_ids) & Q(recipient_id__in=company_user_ids)) |
                    (Q(sender_id__in=company_user_ids) & Q(recipient_id__in=admin_ids))
                ).order_by('created_at')

                last_admin_msg = messages.filter(Q(sender_id__in=admin_ids) | Q(sender__is_staff=True) | Q(sender__is_superuser=True)).last()
                last_reply = messages.exclude(Q(sender_id__in=admin_ids) | Q(sender__is_staff=True) | Q(sender__is_superuser=True)).last()

                items_data.append({
                    'id': item.id,
                    'item_type': item_type,
                    'title': item_title,
                    'custom_id': custom_id,
                    'flag_reason': item.flag_reason or '',
                    'flag_status': item.flag_status or 'unresolved',
                    'created_at': item.created_at,
                    'has_admin_message': last_admin_msg is not None,
                    'last_admin_message': last_admin_msg.content if last_admin_msg else None,
                    'last_admin_message_time': last_admin_msg.created_at if last_admin_msg else None,
                    'admin_user_id': last_admin_msg.sender_id if last_admin_msg else (primary_admin.id if primary_admin else None),
                    'has_company_reply': last_reply is not None,
                    'last_company_reply': last_reply.content if last_reply else None,
                    'last_company_reply_time': last_reply.created_at if last_reply else None,
                    'messages_count': messages.count()
                })

        process_items(flagged_jobs, 'job')
        process_items(flagged_rfps, 'rfp')
        process_items(company_reviews, 'company_review')

        # Always include company channel admin inquiry if admin messages exist for this company
        company_messages = Message.objects.filter(
            Q(company=company) |
            (Q(sender_id__in=admin_ids) & Q(recipient_id__in=company_user_ids)) |
            (Q(sender_id__in=company_user_ids) & Q(recipient_id__in=admin_ids))
        ).order_by('created_at')

        last_admin_msg = company_messages.filter(Q(sender_id__in=admin_ids) | Q(sender__is_staff=True) | Q(sender__is_superuser=True)).last()
        last_reply = company_messages.exclude(Q(sender_id__in=admin_ids) | Q(sender__is_staff=True) | Q(sender__is_superuser=True)).last()

        if last_admin_msg and not any(i.get('has_admin_message') for i in items_data):
            has_company_replied = last_reply is not None and last_reply.created_at > last_admin_msg.created_at
            items_data.append({
                'id': f"channel-{company.id}",
                'item_type': 'company_channel',
                'title': f"Admin Communication Channel - {company.name}",
                'custom_id': f"CMP-{company.company_id or company.id}",
                'flag_reason': 'Direct moderation & clarification inquiry from Platform Administrator',
                'flag_status': 'inquiry',
                'created_at': last_admin_msg.created_at,
                'has_admin_message': True,
                'last_admin_message': last_admin_msg.content,
                'last_admin_message_time': last_admin_msg.created_at,
                'admin_user_id': last_admin_msg.sender_id,
                'has_company_reply': has_company_replied,
                'last_company_reply': last_reply.content if has_company_replied else None,
                'last_company_reply_time': last_reply.created_at if has_company_replied else None,
                'messages_count': company_messages.count()
            })

        return Response(items_data, status=status.HTTP_200_OK)


class PublicProfileView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request, public_id):
        profile = None
        try:
            profile = Profile.objects.filter(public_id=public_id).first()
        except (ValidationError, ValueError, TypeError):
            pass

        if not profile and str(public_id).isdigit():
            profile = Profile.objects.filter(Q(id=int(public_id)) | Q(user_id=int(public_id))).first()

        if profile:
            serializer = UserSerializer(profile.user)
            return Response(serializer.data)

        return Response({"error": "Profile not found"}, status=status.HTTP_404_NOT_FOUND)

class UserSearchView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        query = request.query_params.get('q', '').strip()
        if not query:
            return Response([])
            
        users = User.objects.filter(
            Q(email__icontains=query) | 
            Q(first_name__icontains=query) | 
            Q(last_name__icontains=query)
        ).exclude(id=request.user.id)[:10]
        
        serializer = UserSearchSerializer(users, many=True, context={'request': request})
        return Response(serializer.data)


class FreelancersListView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        query = request.query_params.get('q', '').strip()
        availability = request.query_params.get('availability', '').strip()

        freelancers = User.objects.filter(
            is_active=True,
            profile__is_freelancer=True
        ).select_related('profile').prefetch_related('freelancer_reviews').order_by('-date_joined')

        if availability and availability in ['available', 'busy', 'unavailable']:
            freelancers = freelancers.filter(profile__freelancer_availability=availability)

        if query:
            q_lower = query.lower()
            matching_ids = []
            for u in freelancers:
                prof = getattr(u, 'profile', None)
                skills_val = getattr(prof, 'skills', []) or []
                skills_str = " ".join(skills_val) if isinstance(skills_val, list) else str(skills_val)
                text_to_search = f"{u.first_name or ''} {u.last_name or ''} {u.email or ''} {getattr(prof, 'headline', '') or ''} {getattr(prof, 'about', '') or ''} {getattr(prof, 'location', '') or ''} {skills_str}".lower()
                if q_lower in text_to_search:
                    matching_ids.append(u.id)
            freelancers = freelancers.filter(id__in=matching_ids)

        data = []
        for u in freelancers:
            prof = getattr(u, 'profile', None)
            reviews = u.freelancer_reviews.all()
            avg_rating = 0
            if reviews.exists():
                ratings = [r.rating for r in reviews if r.rating is not None]
                if ratings:
                    avg_rating = round(sum(ratings) / len(ratings), 1)

            skills_list = []
            if prof and prof.skills:
                if isinstance(prof.skills, list):
                    skills_list = prof.skills
                elif isinstance(prof.skills, str):
                    skills_list = [s.strip() for s in prof.skills.split(',') if s.strip()]

            profile_pic_url = None
            if prof and prof.profile_picture:
                try:
                    profile_pic_url = request.build_absolute_uri(prof.profile_picture.url)
                except Exception:
                    profile_pic_url = None

            data.append({
                'id': u.id,
                'email': u.email,
                'first_name': u.first_name,
                'last_name': u.last_name,
                'public_id': prof.public_id if prof else None,
                'headline': prof.headline if prof else '',
                'about': prof.about if prof else '',
                'location': prof.location if prof else '',
                'profile_picture': profile_pic_url,
                'is_freelancer': prof.is_freelancer if prof else True,
                'hourly_rate': prof.hourly_rate if prof else None,
                'freelancer_currency': prof.freelancer_currency if prof else 'AED',
                'freelancer_availability': prof.freelancer_availability if prof else 'available',
                'skills': skills_list,
                'average_rating': avg_rating,
                'reviews_count': len(reviews),
                'date_joined': u.date_joined
            })

        return Response(data, status=status.HTTP_200_OK)


class JobOpeningViewSet(viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]
    serializer_class = JobOpeningSerializer

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['request'] = self.request
        return context

    def get_queryset(self):
        from django.utils import timezone
        queryset = JobOpening.objects.all()
        
        user = self.request.user
        if user.is_authenticated:
            from .models import CompanyMember, Company
            my_companies = Company.objects.filter(creator=user).values_list('id', flat=True)
            my_member_companies = CompanyMember.objects.filter(
                user=user, access_role__in=['super_admin', 'admin', 'hr']
            ).values_list('company_id', flat=True)
            managed_company_ids = set(list(my_companies) + list(my_member_companies))
        else:
            managed_company_ids = []

        search = self.request.query_params.get('search')
        if search:
            queryset = queryset.filter(Q(title__icontains=search) | Q(job_id__icontains=search))

        company_id = self.request.query_params.get('company_id')

        if company_id:
            queryset = queryset.filter(company_id=company_id)
            try:
                if int(company_id) not in managed_company_ids:
                    queryset = queryset.filter(
                        is_active=True, is_flagged=False
                    ).filter(
                        Q(expires_at__isnull=True) | Q(expires_at__gt=timezone.now())
                    )
            except (ValueError, TypeError):
                queryset = queryset.filter(
                    is_active=True, is_flagged=False
                ).filter(
                    Q(expires_at__isnull=True) | Q(expires_at__gt=timezone.now())
                )
        else:
            if self.action in ['retrieve', 'update', 'partial_update', 'destroy']:
                # Allow access if it's active & unflagged OR if the job belongs to a managed company
                queryset = queryset.filter(
                    Q(is_active=True, is_flagged=False) | Q(company_id__in=managed_company_ids)
                )
            else:
                # Candidate/user dashboard: show active, unflagged, and non-expired jobs
                queryset = queryset.filter(
                    is_active=True, is_flagged=False
                ).filter(
                    Q(expires_at__isnull=True) | Q(expires_at__gt=timezone.now())
                )

        return queryset.order_by('-created_at')

    @action(detail=True, methods=['post'], permission_classes=[permissions.IsAuthenticated])
    def flag(self, request, pk=None):
        job = self.get_object()
        job.is_flagged = True
        job.flag_status = 'unresolved'
        reason = request.data.get('reason', '')
        if reason:
            if job.flag_reason:
                job.flag_reason += f"\n- {request.user.email}: {reason}"
            else:
                job.flag_reason = f"- {request.user.email}: {reason}"
        job.flagged_by.add(request.user)
        job.save()

        # Notify admins about the new flag activity
        sender_name = f"{request.user.first_name} {request.user.last_name}".strip() or request.user.email
        admin_users = User.objects.filter(Q(is_staff=True) | Q(is_superuser=True))
        for admin in admin_users:
            Notification.objects.create(
                recipient=admin,
                sender=request.user,
                message=f"🚩 New flag on '{job.title}' by {sender_name}: '{reason[:40]}'",
                target_url="/admin?tab=flagged_reviews"
            )

        return Response({"message": "Job opening flagged successfully"}, status=status.HTTP_200_OK)

    def check_company_access(self, company):
        if not can_manage_company_hr(self.request.user, company):
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied("You do not have permission to manage this company's job openings.")

    def perform_create(self, serializer):
        company = serializer.validated_data.get('company')
        self.check_company_access(company)

        # Credit enforcement: check for active subscription with remaining credits
        subscription = CompanySubscription.objects.filter(company=company, is_active=True).select_related('plan').first()
        if not subscription:
            from rest_framework.exceptions import ValidationError
            raise ValidationError({"error": "No active plan. Please subscribe to a plan before posting jobs."})

        if subscription.is_credits_exhausted:
            from rest_framework.exceptions import ValidationError
            raise ValidationError({"error": f"Job posting credits exhausted. Your {subscription.plan.display_name} plan allows {subscription.plan.max_jobs} jobs. Please upgrade your plan."})

        # Calculate expires_at based on plan duration
        from django.utils import timezone
        import datetime
        expires_at = timezone.now() + datetime.timedelta(days=subscription.plan.job_duration_days)

        # Save the job with expiration
        job = serializer.save(expires_at=expires_at)

        # Increment jobs_used
        subscription.jobs_used += 1
        subscription.save()

        log_user_activity(
            request=self.request,
            user=self.request.user,
            action_type='JOB_CREATE',
            action_title=f"Posted job opening: {job.title}",
            details={'job_id': job.id, 'job_title': job.title, 'company': company.name if company else ''}
        )

    def perform_update(self, serializer):
        company = self.get_object().company
        self.check_company_access(company)
        job = serializer.save()
        log_user_activity(
            request=self.request,
            user=self.request.user,
            action_type='JOB_UPDATE',
            action_title=f"Updated job opening: {job.title}",
            details={'job_id': job.id, 'job_title': job.title}
        )


    def perform_destroy(self, instance):
        self.check_company_access(instance.company)
        instance.delete()


class JobApplicationViewSet(viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = JobApplicationSerializer

    def get_queryset(self):
        user = self.request.user
        job_id = self.request.query_params.get('job_id')
        company_id = self.request.query_params.get('company_id')

        # Company owner, admin, or HR should see applications for their company/job
        # Otherwise, user should only see applications they submitted.
        my_companies = Company.objects.filter(creator=user).values_list('id', flat=True)
        my_member_companies = CompanyMember.objects.filter(
            user=user, access_role__in=['super_admin', 'admin', 'hr']
        ).values_list('company_id', flat=True)
        all_my_company_ids = list(set(list(my_companies) + list(my_member_companies)))

        queryset = JobApplication.objects.all()

        if self.action in ['retrieve', 'update', 'partial_update', 'destroy']:
            queryset = queryset.filter(
                Q(applicant=user) | 
                Q(job_opening__company_id__in=all_my_company_ids)
            )
        elif job_id:
            queryset = queryset.filter(job_opening_id=job_id)
            if not queryset.filter(job_opening__company_id__in=all_my_company_ids).exists():
                queryset = queryset.filter(applicant=user)
        elif company_id:
            if int(company_id) in all_my_company_ids:
                queryset = queryset.filter(job_opening__company_id=company_id)
            else:
                queryset = queryset.none()
        else:
            # Only return applications submitted by the current user when viewing 'My Applications'
            queryset = queryset.filter(applicant=user)

        return queryset.order_by('-created_at')

    def perform_create(self, serializer):
        job_opening = serializer.validated_data.get('job_opening')
        if job_opening and job_opening.is_expired:
            from rest_framework.exceptions import ValidationError
            raise ValidationError({"error": "Cannot apply to an expired job opening."})

        user = self.request.user
        if job_opening:
            if JobApplication.objects.filter(job_opening=job_opening, applicant=user).exists():
                from rest_framework.exceptions import ValidationError
                raise ValidationError({"detail": "You have already submitted an application for this job opening."})

            if job_opening.company:
                company = job_opening.company
                is_owner = company.creator_id == user.id
                is_member = CompanyMember.objects.filter(company=company, user=user).exists()
                if is_owner or is_member:
                    from rest_framework.exceptions import ValidationError
                    raise ValidationError({"detail": "You cannot apply to a job opening posted by your own company."})

        app = serializer.save(applicant=self.request.user, status='applied')
        job = app.job_opening
        log_user_activity(
            request=self.request,
            user=self.request.user,
            action_type='JOB_APPLY',
            action_title=f"Applied for job: {job.title if job else 'Job'}",
            details={
                'job_id': job.id if job else None,
                'job_title': job.title if job else '',
                'company': job.company.name if (job and job.company) else '',
                'application_id': app.id
            }
        )


    def perform_update(self, serializer):
        instance = self.get_object()
        user = self.request.user
        is_hr = can_manage_company_hr(user, instance.job_opening.company)
        is_applicant = instance.applicant == user

        if not (is_hr or is_applicant):
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied("You do not have permission to update this application.")
        
        serializer.save()


class RFPViewSet(viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]
    serializer_class = RFPSerializer

    def get_queryset(self):
        queryset = RFP.objects.all()
        
        user = self.request.user
        if user.is_authenticated:
            from .models import CompanyMember, Company
            my_companies = Company.objects.filter(creator=user).values_list('id', flat=True)
            my_member_companies = CompanyMember.objects.filter(
                user=user, access_role__in=['super_admin', 'admin']
            ).values_list('company_id', flat=True)
            managed_company_ids = set(list(my_companies) + list(my_member_companies))
        else:
            managed_company_ids = []

        search = self.request.query_params.get('search')
        if search:
            queryset = queryset.filter(Q(title__icontains=search) | Q(rfp_id__icontains=search))

        company_id = self.request.query_params.get('company_id')
        if company_id:
            queryset = queryset.filter(company_id=company_id)
            try:
                if int(company_id) not in managed_company_ids:
                    queryset = queryset.filter(is_active=True)
            except (ValueError, TypeError):
                queryset = queryset.filter(is_active=True)
        else:
            if self.action in ['retrieve', 'update', 'partial_update', 'destroy']:
                # Allow access if it's active, OR if the RFP belongs to a managed company, OR if user submitted an interest
                queryset = queryset.filter(
                    Q(is_active=True) | Q(company_id__in=managed_company_ids) | Q(interests__user=user)
                ).distinct()
            else:
                queryset = queryset.filter(is_active=True)
            
        return queryset.order_by('-created_at')

    @action(detail=True, methods=['post'], permission_classes=[permissions.IsAuthenticated])
    def flag(self, request, pk=None):
        rfp = self.get_object()
        rfp.is_flagged = True
        rfp.flag_status = 'unresolved'
        reason = request.data.get('reason', '')
        if reason:
            if rfp.flag_reason:
                rfp.flag_reason += f"\n- {request.user.email}: {reason}"
            else:
                rfp.flag_reason = f"- {request.user.email}: {reason}"
        rfp.flagged_by.add(request.user)
        rfp.save()

        # Notify admins about the new flag activity
        sender_name = f"{request.user.first_name} {request.user.last_name}".strip() or request.user.email
        admin_users = User.objects.filter(Q(is_staff=True) | Q(is_superuser=True))
        for admin in admin_users:
            Notification.objects.create(
                recipient=admin,
                sender=request.user,
                message=f"🚩 New flag on RFP '{rfp.title}' by {sender_name}: '{reason[:40]}'",
                target_url="/admin?tab=flagged_reviews"
            )

        return Response({"message": "RFP flagged successfully"}, status=status.HTTP_200_OK)

    def check_company_access(self, company):
        if not can_manage_company_rfp(self.request.user, company):
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied("You do not have permission to manage this company's RFPs.")

    def perform_create(self, serializer):
        company = serializer.validated_data.get('company')
        self.check_company_access(company)
        rfp = serializer.save()
        log_user_activity(self.request, self.request.user, "RFP_CREATE", f"Created RFP: {rfp.title}")

    def perform_update(self, serializer):
        company = self.get_object().company
        self.check_company_access(company)
        rfp = serializer.save()
        log_user_activity(self.request, self.request.user, "RFP_UPDATE", f"Updated RFP: {rfp.title}")

    def perform_destroy(self, instance):
        self.check_company_access(instance.company)
        instance.delete()


class RFPInterestViewSet(viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = RFPInterestSerializer

    def get_queryset(self):
        user = self.request.user
        rfp_id = self.request.query_params.get('rfp_id')
        company_id = self.request.query_params.get('company_id')
        applicant_company_id = self.request.query_params.get('applicant_company_id') or self.request.query_params.get('submitted_by_company_id')

        my_companies = Company.objects.filter(creator=user).values_list('id', flat=True)
        my_member_companies = CompanyMember.objects.filter(user=user).values_list('company_id', flat=True)
        all_my_company_ids = list(set(list(my_companies) + list(my_member_companies)))

        queryset = RFPInterest.objects.all()

        if self.action in ['retrieve', 'update', 'partial_update', 'destroy']:
            queryset = queryset.filter(
                Q(user=user) | 
                Q(rfp__company_id__in=all_my_company_ids) |
                Q(applicant_company_id__in=all_my_company_ids)
            )
        elif rfp_id:
            queryset = queryset.filter(rfp_id=rfp_id)
            if not queryset.filter(rfp__company_id__in=all_my_company_ids).exists():
                queryset = queryset.filter(user=user)
        elif company_id:
            try:
                # Convert to int to check inside all_my_company_ids (since company_id query parameter is a string)
                comp_id = int(company_id)
                if comp_id in all_my_company_ids:
                    queryset = queryset.filter(rfp__company_id=comp_id)
                else:
                    queryset = queryset.none()
            except ValueError:
                queryset = queryset.none()
        elif applicant_company_id:
            try:
                comp_id = int(applicant_company_id)
                if comp_id in all_my_company_ids:
                    queryset = queryset.filter(applicant_company_id=comp_id)
                else:
                    queryset = queryset.none()
            except ValueError:
                queryset = queryset.none()
        else:
            queryset = queryset.filter(user=user)

        return queryset.order_by('-created_at')

    def perform_create(self, serializer):
        rfp = serializer.validated_data.get('rfp')
        user = self.request.user
        if rfp and rfp.company:
            company = rfp.company
            is_owner = company.creator_id == user.id
            is_member = CompanyMember.objects.filter(company=company, user=user).exists()
            if is_owner or is_member:
                from rest_framework.exceptions import ValidationError
                raise ValidationError({"detail": "You cannot express interest in an RFP created by your own company."})

        # Check for applicant_company passed in request.data
        applicant_company_id = self.request.data.get('applicant_company') or self.request.data.get('applicant_company_id')
        applicant_company = None
        if applicant_company_id:
            user_companies = Company.objects.filter(
                Q(creator=user) | Q(members=user) | Q(company_members__user=user)
            ).distinct()
            applicant_company = user_companies.filter(id=applicant_company_id).first()

        save_kwargs = {'user': self.request.user}
        if applicant_company:
            save_kwargs['applicant_company'] = applicant_company
            if not serializer.validated_data.get('company_name'):
                save_kwargs['company_name'] = applicant_company.name

        rfp_interest = serializer.save(**save_kwargs)
        
        log_user_activity(self.request, self.request.user, "RFP_INTEREST", f"Submitted Proposal for RFP: {rfp_interest.rfp.title}")
        
        # Notify the company admins/owner
        company = rfp_interest.rfp.company
        
        recipients = set()
        if company.creator:
            recipients.add(company.creator)
            
        admins = CompanyMember.objects.filter(company=company, access_role='admin').select_related('user')
        for admin_member in admins:
            if admin_member.user:
                recipients.add(admin_member.user)
                
        applicant_display_name = rfp_interest.applicant_company.name if rfp_interest.applicant_company else rfp_interest.company_name
        for recipient in recipients:
            if recipient != self.request.user:
                Notification.objects.create(
                    recipient=recipient,
                    sender=self.request.user,
                    message=f"{applicant_display_name} showed interest in your RFP '{rfp.title}'.",
                    target_url=f"/company/{company.id}/rfp-interests"
                )

        # Notify the expressing freelancer with response time
        response_days = company.rfp_response_days or 5
        Notification.objects.create(
            recipient=self.request.user,
            sender=company.creator if company.creator else None,
            message=f"Thank you for expressing interest in RFP '{rfp.title}'. Usually, the company responds in {response_days} days.",
            target_url=f"/rfps/{rfp.id}"
        )

    def perform_update(self, serializer):
        old_instance = self.get_object()
        new_instance = serializer.save()
        
        log_user_activity(self.request, self.request.user, "RFP_UPDATE", f"Updated Proposal for RFP: {new_instance.rfp.title}")
        
        # Check if status has changed
        if old_instance.status != new_instance.status:
            status_msg = None
            if new_instance.status == 'accepted':
                status_msg = f"Your proposal for RFP '{new_instance.rfp.title}' was accepted by {new_instance.rfp.company.name}."
            elif new_instance.status == 'rejected':
                status_msg = f"Your proposal for RFP '{new_instance.rfp.title}' was declined by {new_instance.rfp.company.name}."

            if status_msg:
                notified_users = set()
                if new_instance.user and new_instance.user != self.request.user:
                    Notification.objects.create(
                        recipient=new_instance.user,
                        sender=self.request.user,
                        message=status_msg,
                        target_url="/my-rfp-interests"
                    )
                    notified_users.add(new_instance.user.id)

                if new_instance.applicant_company:
                    comp_admins = User.objects.filter(
                        Q(created_companies=new_instance.applicant_company) |
                        Q(company_memberships__company=new_instance.applicant_company, company_memberships__access_role__in=['super_admin', 'admin'])
                    ).distinct()
                    for admin_user in comp_admins:
                        if admin_user.id not in notified_users and admin_user != self.request.user:
                            Notification.objects.create(
                                recipient=admin_user,
                                sender=self.request.user,
                                message=f"[{new_instance.applicant_company.name}] {status_msg}",
                                target_url="/my-rfp-interests"
                            )
                            notified_users.add(admin_user.id)


class JobPostPlanViewSet(viewsets.ModelViewSet):
    """List and manage available job posting plans."""
    serializer_class = JobPostPlanSerializer

    def get_queryset(self):
        if self.request.user and self.request.user.is_staff:
            return JobPostPlan.objects.all().order_by('price')
        return JobPostPlan.objects.filter(is_active=True).order_by('price')

    def get_permissions(self):
        if self.action in ['list', 'retrieve']:
            return [permissions.IsAuthenticated()]
        return [permissions.IsAdminUser()]


class NotificationViewSet(viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = NotificationSerializer

    def get_queryset(self):
        return Notification.objects.filter(recipient=self.request.user).order_by('-created_at')

    @action(detail=False, methods=['post'], url_path='mark-all-read')
    def mark_all_read(self, request):
        Notification.objects.filter(recipient=request.user, is_read=False).update(is_read=True)
        return Response({"message": "All notifications marked as read."}, status=status.HTTP_200_OK)

    @action(detail=True, methods=['post'], url_path='mark-read')
    def mark_read(self, request, pk=None):
        notification = self.get_object()
        notification.is_read = True
        notification.save()
        return Response({"message": "Notification marked as read."}, status=status.HTTP_200_OK)


class MessageViewSet(viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = MessageSerializer

    def get_queryset(self):
        user = self.request.user
        company_id = self.request.query_params.get('company_id')
        mode = self.request.query_params.get('mode')
        rfp_id = self.request.query_params.get('rfp_id')

        my_companies = Company.objects.filter(
            Q(creator=user) | Q(members=user) | Q(company_members__user=user)
        ).values_list('id', flat=True).distinct()
        all_my_company_ids = set(my_companies)

        if company_id:
            try:
                c_id = int(company_id)
                if c_id in all_my_company_ids or user.is_staff or user.is_superuser:
                    qs = Message.objects.filter(
                        Q(company_id=c_id) | Q(sender_company_id=c_id)
                    )
                else:
                    qs = Message.objects.none()
            except ValueError:
                qs = Message.objects.none()
        elif mode == 'personal':
            # Strictly personal conversations: exclude messages addressed to or from user's companies
            qs = Message.objects.filter(
                (Q(sender=user) & Q(sender_company__isnull=True)) | Q(recipient=user)
            ).exclude(
                company_id__in=all_my_company_ids
            )
        else:
            qs = Message.objects.filter(
                Q(sender=user) | Q(recipient=user) | Q(company_id__in=all_my_company_ids) | Q(sender_company_id__in=all_my_company_ids)
            )

        if rfp_id:
            try:
                qs = qs.filter(rfp_id=int(rfp_id))
            except ValueError:
                pass

        return qs.distinct().order_by('created_at')

    def perform_create(self, serializer):
        user = self.request.user
        company_id = self.request.data.get('company_id') or self.request.data.get('company')
        recipient_id = self.request.data.get('recipient_id') or self.request.data.get('recipient')
        sender_company_id = self.request.data.get('sender_company_id') or self.request.data.get('sender_company')
        rfp_id = self.request.data.get('rfp_id') or self.request.data.get('rfp')

        company = None
        if company_id:
            company = Company.objects.filter(id=company_id).first()

        sender_company = None
        if sender_company_id:
            user_companies = Company.objects.filter(
                Q(creator=user) | Q(members=user) | Q(company_members__user=user)
            ).distinct()
            sender_company = user_companies.filter(id=sender_company_id).first()

        rfp = None
        if rfp_id:
            rfp = RFP.objects.filter(id=rfp_id).first()
            if not company and rfp and rfp.company:
                if not sender_company or sender_company.id != rfp.company.id:
                    company = rfp.company

        recipient = None
        if recipient_id:
            recipient = User.objects.filter(id=recipient_id).first()

        save_kwargs = {'sender': user}
        if company:
            save_kwargs['company'] = company
        if sender_company:
            save_kwargs['sender_company'] = sender_company
        if recipient:
            save_kwargs['recipient'] = recipient
        if rfp:
            save_kwargs['rfp'] = rfp

        msg = serializer.save(**save_kwargs)

        # Build sender display name for notifications
        user_name = f"{user.first_name} {user.last_name}".strip() or user.email
        if sender_company:
            sender_display = f"{sender_company.name} ({user_name})"
        else:
            sender_display = user_name

        rfp_suffix = f" on RFP: '{rfp.title[:30]}'" if rfp else ""
        notification_url = f"/rfps/{rfp.id}" if rfp else "/messages"

        if recipient and (recipient.is_staff or recipient.is_superuser):
            Notification.objects.create(
                recipient=recipient,
                sender=user,
                message=f"Message from {sender_display}{rfp_suffix}: '{msg.content[:45]}'",
                target_url="/admin?tab=flagged_reviews"
            )
        elif recipient and recipient != user:
            Notification.objects.create(
                recipient=recipient,
                sender=user,
                message=f"New message from {sender_display}{rfp_suffix}: '{msg.content[:45]}'",
                target_url=notification_url
            )
        elif company:
            company_admins = User.objects.filter(
                Q(created_companies=company) |
                Q(company_memberships__company=company, company_memberships__access_role__in=['super_admin', 'admin'])
            ).distinct().exclude(id=user.id)
            for admin_user in company_admins:
                Notification.objects.create(
                    recipient=admin_user,
                    sender=user,
                    message=f"Inquiry for {company.name}{rfp_suffix} from {sender_display}: '{msg.content[:45]}'",
                    target_url=notification_url
                )

    @action(detail=False, methods=['post'], permission_classes=[permissions.IsAuthenticated])
    def share(self, request):
        user = request.user
        raw_ids = request.data.get('recipient_ids') or []
        content = (request.data.get('content') or '').strip()

        if not isinstance(raw_ids, list) or len(raw_ids) == 0:
            return Response(
                {"error": "Please select at least one connection."},
                status=status.HTTP_400_BAD_REQUEST
            )
        if len(raw_ids) > 20:
            return Response(
                {"error": "You can share with up to 20 connections at a time."},
                status=status.HTTP_400_BAD_REQUEST
            )
        if not content:
            return Response(
                {"error": "Message content is required."},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            requested_ids = {int(rid) for rid in raw_ids}
        except (ValueError, TypeError):
            return Response(
                {"error": "Invalid recipient IDs."},
                status=status.HTTP_400_BAD_REQUEST
            )

        accepted_conns = Connection.objects.filter(
            status='accepted'
        ).filter(
            Q(sender=user) | Q(receiver=user)
        )
        connected_user_ids = {
            c.receiver_id if c.sender_id == user.id else c.sender_id
            for c in accepted_conns
        }
        valid_ids = [rid for rid in requested_ids if rid in connected_user_ids]
        if not valid_ids:
            return Response(
                {"error": "No valid accepted connections selected."},
                status=status.HTTP_400_BAD_REQUEST
            )

        sender_name = f"{user.first_name} {user.last_name}".strip() or user.email
        recipients = User.objects.filter(id__in=valid_ids)
        sent_ids = []
        for recipient in recipients:
            Message.objects.create(
                sender=user,
                recipient=recipient,
                content=content,
            )
            Notification.objects.create(
                recipient=recipient,
                sender=user,
                message=f"{sender_name} shared a post with you: '{content[:45]}'",
                target_url="/messages",
            )
            sent_ids.append(recipient.id)

        return Response(
            {"sent_count": len(sent_ids), "recipient_ids": sent_ids},
            status=status.HTTP_201_CREATED
        )

    @action(detail=False, methods=['get'])
    def conversations(self, request):
        user = request.user
        company_id = request.query_params.get('company_id')
        import datetime as dt
        min_dt = dt.datetime(1970, 1, 1, tzinfo=dt.timezone.utc)
        
        my_companies = Company.objects.filter(
            Q(creator=user) | Q(members=user) | Q(company_members__user=user)
        ).values_list('id', flat=True).distinct()
        company_ids = set(my_companies)

        conversations_data = []

        if company_id:
            try:
                comp_id_int = int(company_id)
                comp = Company.objects.get(id=comp_id_int)
                if comp_id_int not in company_ids and not (user.is_staff or user.is_superuser):
                    return Response({"error": "Permission denied for company messages"}, status=status.HTTP_403_FORBIDDEN)
            except (ValueError, Company.DoesNotExist):
                return Response({"error": "Company not found"}, status=status.HTTP_404_NOT_FOUND)

            comp_msgs = Message.objects.filter(Q(company=comp) | Q(sender_company=comp)).distinct()

            # 1. Official Admin support channel
            last_comp_msg = comp_msgs.filter(Q(sender__is_staff=True) | Q(recipient__is_staff=True)).order_by('-created_at').first()
            unread_comp_count = comp_msgs.filter(Q(sender__is_staff=True), is_read=False).count()
            conversations_data.append({
                'id': f"company_{comp.id}",
                'is_company_channel': True,
                'company_id': comp.id,
                'email': f"Official Admin Inquiry & Clarification Channel ({comp.name})",
                'name': "Xanatz Admin Support",
                'company_name': comp.name,
                'profile_picture': None,
                'last_message': last_comp_msg.content if last_comp_msg else "Official clarification channel with Xanatz Admins",
                'last_message_time': last_comp_msg.created_at if last_comp_msg else comp.created_at,
                'unread_count': unread_comp_count
            })

            # 2. RFP threads involving this company
            rfp_ids = comp_msgs.exclude(rfp__isnull=True).values_list('rfp_id', flat=True).distinct()
            for r_id in rfp_ids:
                try:
                    r_obj = RFP.objects.get(id=r_id)
                    r_msgs = comp_msgs.filter(rfp_id=r_id)

                    # Distinct partner companies on this RFP
                    other_comp_ids = set(
                        list(r_msgs.exclude(sender_company=comp).values_list('sender_company_id', flat=True)) +
                        list(r_msgs.exclude(company=comp).values_list('company_id', flat=True))
                    )
                    other_comp_ids.discard(None)
                    for oc_id in other_comp_ids:
                        try:
                            oc = Company.objects.get(id=oc_id)
                            t_msgs = r_msgs.filter(
                                (Q(company=comp, sender_company=oc) | Q(company=oc, sender_company=comp))
                            )
                            last_t_msg = t_msgs.order_by('-created_at').first()
                            unread_cnt = t_msgs.filter(is_read=False).exclude(sender=user).count()
                            logo_url = request.build_absolute_uri(oc.logo.url) if oc.logo else None

                            conversations_data.append({
                                'id': f"rfp_{r_obj.id}_comp_{oc.id}",
                                'is_rfp_chat': True,
                                'rfp_id': r_obj.id,
                                'rfp_title': r_obj.title,
                                'company_id': oc.id,
                                'company_name': oc.name,
                                'name': oc.name,
                                'email': f"Proposal / Discussion on {r_obj.title}",
                                'profile_picture': logo_url,
                                'last_message': last_t_msg.content if last_t_msg else "",
                                'last_message_time': last_t_msg.created_at if last_t_msg else r_obj.created_at,
                                'unread_count': unread_cnt
                            })
                        except Company.DoesNotExist:
                            pass

                    # Distinct individual users on this RFP
                    indiv_user_ids = set(
                        list(r_msgs.filter(sender_company__isnull=True).values_list('sender_id', flat=True)) +
                        list(r_msgs.values_list('recipient_id', flat=True))
                    )
                    indiv_user_ids.discard(None)
                    comp_u_ids = set(CompanyMember.objects.filter(company=comp).values_list('user_id', flat=True))
                    if comp.creator_id:
                        comp_u_ids.add(comp.creator_id)
                    indiv_user_ids = indiv_user_ids - comp_u_ids

                    for u_id in indiv_user_ids:
                        try:
                            u_obj = User.objects.get(id=u_id)
                            t_msgs = r_msgs.filter(
                                (Q(company=comp, sender=u_obj, sender_company__isnull=True) | Q(sender_company=comp, recipient=u_obj))
                            )
                            last_t_msg = t_msgs.order_by('-created_at').first()
                            unread_cnt = t_msgs.filter(is_read=False).exclude(sender=user).count()
                            pic_url = request.build_absolute_uri(u_obj.profile.profile_picture.url) if hasattr(u_obj, 'profile') and u_obj.profile.profile_picture else None
                            p_name = f"{u_obj.first_name or ''} {u_obj.last_name or ''}".strip() or u_obj.email

                            conversations_data.append({
                                'id': f"rfp_{r_obj.id}_user_{u_obj.id}",
                                'is_rfp_chat': True,
                                'rfp_id': r_obj.id,
                                'rfp_title': r_obj.title,
                                'user_id': u_obj.id,
                                'name': p_name,
                                'email': u_obj.email,
                                'profile_picture': pic_url,
                                'last_message': last_t_msg.content if last_t_msg else "",
                                'last_message_time': last_t_msg.created_at if last_t_msg else r_obj.created_at,
                                'unread_count': unread_cnt
                            })
                        except User.DoesNotExist:
                            pass
                except RFP.DoesNotExist:
                    pass

            conversations_data.sort(key=lambda x: x['last_message_time'] or min_dt, reverse=True)
            return Response(conversations_data)

        # Personal conversations (Default or mode=personal)
        # 1. Personal RFP conversations (User inquiring as individual with an RFP company)
        personal_rfp_msgs = Message.objects.filter(
            rfp__isnull=False
        ).filter(
            (Q(sender=user) & Q(sender_company__isnull=True)) |
            Q(recipient=user)
        ).exclude(
            company_id__in=company_ids
        ).exclude(
            sender_company_id__in=company_ids
        ).distinct()

        rfp_comp_pairs = set()
        for m in personal_rfp_msgs.select_related('rfp', 'company', 'sender_company'):
            target_comp_id = m.sender_company_id if m.sender_company_id else m.company_id
            if m.rfp_id and target_comp_id:
                rfp_comp_pairs.add((m.rfp_id, target_comp_id))

        for r_id, c_id in rfp_comp_pairs:
            try:
                r_obj = RFP.objects.get(id=r_id)
                c_obj = Company.objects.get(id=c_id)
                t_msgs = personal_rfp_msgs.filter(rfp_id=r_id).filter(
                    Q(company_id=c_id) | Q(sender_company_id=c_id)
                )
                last_t_msg = t_msgs.order_by('-created_at').first()
                unread_cnt = t_msgs.filter(is_read=False).exclude(sender=user).count()
                logo_url = request.build_absolute_uri(c_obj.logo.url) if c_obj.logo else None

                conversations_data.append({
                    'id': f"rfp_{r_obj.id}_comp_{c_obj.id}",
                    'is_rfp_chat': True,
                    'is_company_channel': False,
                    'rfp_id': r_obj.id,
                    'rfp_title': r_obj.title,
                    'company_id': c_obj.id,
                    'company_name': c_obj.name,
                    'name': c_obj.name,
                    'email': f"RFP: {r_obj.title}",
                    'profile_picture': logo_url,
                    'last_message': last_t_msg.content if last_t_msg else "",
                    'last_message_time': last_t_msg.created_at if last_t_msg else r_obj.created_at,
                    'unread_count': unread_cnt
                })
            except (RFP.DoesNotExist, Company.DoesNotExist):
                pass

        # 2. Non-RFP direct 1-on-1 user conversations
        sent_recipients = Message.objects.filter(
            sender=user, sender_company__isnull=True, rfp__isnull=True, company__isnull=True
        ).values_list('recipient', flat=True)
        received_senders = Message.objects.filter(
            recipient=user, sender_company__isnull=True, rfp__isnull=True, company__isnull=True
        ).values_list('sender', flat=True)

        partner_ids = set(list(sent_recipients) + list(received_senders))
        partner_ids.discard(None)
        partner_ids.discard(user.id)

        partners = User.objects.filter(id__in=partner_ids)
        for partner in partners:
            last_msg = Message.objects.filter(
                rfp__isnull=True, company__isnull=True, sender_company__isnull=True
            ).filter(
                (Q(sender=user) & Q(recipient=partner)) | 
                (Q(sender=partner) & Q(recipient=user))
            ).order_by('-created_at').first()
            
            unread_count = Message.objects.filter(
                sender=partner,
                recipient=user,
                rfp__isnull=True,
                company__isnull=True,
                sender_company__isnull=True,
                is_read=False
            ).count()
            
            partner_name = f"{partner.first_name or ''} {partner.last_name or ''}".strip()
            partner_name = partner_name or partner.email
            
            profile_pic_url = None
            if hasattr(partner, 'profile') and partner.profile.profile_picture:
                profile_pic_url = request.build_absolute_uri(partner.profile.profile_picture.url)
                
            conversations_data.append({
                'id': partner.id,
                'is_company_channel': False,
                'email': partner.email,
                'name': partner_name,
                'profile_picture': profile_pic_url,
                'last_message': last_msg.content if last_msg else "",
                'last_message_time': last_msg.created_at if last_msg else None,
                'unread_count': unread_count
            })
            
        conversations_data.sort(key=lambda x: x['last_message_time'] or min_dt, reverse=True)
        return Response(conversations_data)

    @action(detail=False, methods=['get'])
    def chat(self, request):
        user = request.user
        rfp_id = request.query_params.get('rfp_id')
        company_id = request.query_params.get('company_id')
        sender_company_id = request.query_params.get('sender_company_id')
        partner_id = request.query_params.get('user_id')

        my_companies = set(Company.objects.filter(
            Q(creator=user) | Q(members=user) | Q(company_members__user=user)
        ).values_list('id', flat=True))

        if rfp_id:
            try:
                r_id = int(rfp_id)
                rfp = RFP.objects.get(id=r_id)
            except (ValueError, RFP.DoesNotExist):
                return Response({"error": "RFP not found"}, status=status.HTTP_404_NOT_FOUND)

            rfp_messages = Message.objects.filter(rfp_id=r_id)

            if sender_company_id:
                try:
                    s_id = int(sender_company_id)
                    if s_id not in my_companies and not (user.is_staff or user.is_superuser):
                        return Response({"error": "Permission denied for this company"}, status=status.HTTP_403_FORBIDDEN)
                    
                    if company_id and str(company_id) != str(s_id):
                        c_id = int(company_id)
                        rfp_messages = rfp_messages.filter(
                            (Q(company_id=c_id) & Q(sender_company_id=s_id)) |
                            (Q(company_id=s_id) & Q(sender_company_id=c_id))
                        )
                    elif partner_id:
                        p_id = int(partner_id)
                        rfp_messages = rfp_messages.filter(
                            (Q(company_id=s_id) & Q(sender_id=p_id) & Q(sender_company__isnull=True)) |
                            (Q(sender_company_id=s_id) & Q(recipient_id=p_id))
                        )
                    else:
                        if s_id != rfp.company_id:
                            rfp_messages = rfp_messages.filter(
                                (Q(company_id=rfp.company_id) & Q(sender_company_id=s_id)) |
                                (Q(company_id=s_id) & Q(sender_company_id=rfp.company_id))
                            )
                        else:
                            rfp_messages = rfp_messages.filter(
                                Q(company_id=s_id) | Q(sender_company_id=s_id)
                            )
                except ValueError:
                    return Response({"error": "Invalid company id"}, status=status.HTTP_400_BAD_REQUEST)
            else:
                # Personal user chatting about RFP
                if partner_id:
                    p_id = int(partner_id)
                    rfp_messages = rfp_messages.filter(
                        (Q(sender=user) & Q(recipient_id=p_id)) |
                        (Q(sender_id=p_id) & Q(recipient=user))
                    )
                else:
                    target_comp_id = int(company_id) if company_id else rfp.company_id
                    rfp_messages = rfp_messages.filter(
                        (Q(company_id=target_comp_id) & Q(sender=user) & Q(sender_company__isnull=True)) |
                        (Q(recipient=user) & (Q(company_id=target_comp_id) | Q(sender_company_id=target_comp_id)))
                    )

            serializer = MessageSerializer(rfp_messages.distinct().order_by('created_at'), many=True, context={'request': request})
            return Response(serializer.data)

        if company_id:
            try:
                comp = Company.objects.get(id=company_id)
                is_company_member = (comp.creator_id == user.id) or CompanyMember.objects.filter(company=comp, user=user).exists()
                if not (user.is_staff or user.is_superuser or is_company_member):
                    return Response({"error": "Permission denied for company chat"}, status=status.HTTP_403_FORBIDDEN)
            except Company.DoesNotExist:
                return Response({"error": "Company not found"}, status=status.HTTP_404_NOT_FOUND)

            company_user_ids = set(CompanyMember.objects.filter(company=comp).values_list('user_id', flat=True))
            if comp.creator_id:
                company_user_ids.add(comp.creator_id)

            messages = Message.objects.filter(
                Q(company_id=company_id) |
                (Q(sender=user) & Q(recipient_id__in=company_user_ids)) |
                (Q(sender_id__in=company_user_ids) & Q(recipient=user)) |
                ((Q(sender=user) & Q(recipient_id=partner_id)) if partner_id else Q(pk__in=[])) |
                ((Q(sender_id=partner_id) & Q(recipient=user)) if partner_id else Q(pk__in=[])) |
                ((Q(sender_id=partner_id) & Q(recipient_id__in=company_user_ids)) if partner_id else Q(pk__in=[])) |
                ((Q(sender_id__in=company_user_ids) & Q(recipient_id=partner_id)) if partner_id else Q(pk__in=[]))
            ).distinct().order_by('created_at')
            serializer = MessageSerializer(messages, many=True, context={'request': request})
            return Response(serializer.data)

        if partner_id:
            partner_user = User.objects.filter(id=partner_id).first()
            partner_company_ids = []
            if partner_user:
                partner_company_ids = list(Company.objects.filter(creator=partner_user).values_list('id', flat=True)) + \
                                      list(CompanyMember.objects.filter(user=partner_user).values_list('company_id', flat=True))
            
            my_company_ids = list(Company.objects.filter(creator=user).values_list('id', flat=True)) + \
                             list(CompanyMember.objects.filter(user=user).values_list('company_id', flat=True))

            all_company_ids = set(partner_company_ids + my_company_ids)

            messages = Message.objects.filter(
                (Q(sender=user) & Q(recipient_id=partner_id)) | 
                (Q(sender_id=partner_id) & Q(recipient=user)) |
                (Q(company_id__in=all_company_ids) & (Q(sender=user) | Q(recipient=user) | Q(sender_id=partner_id) | Q(recipient_id=partner_id)) if all_company_ids else Q(pk__in=[]))
            ).distinct().order_by('created_at')
            serializer = MessageSerializer(messages, many=True, context={'request': request})
            return Response(serializer.data)

        return Response({"error": "user_id or company_id parameter is required"}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=['post'], url_path='mark-read')
    def mark_read(self, request):
        user = request.user
        sender_id = request.data.get('sender_id')
        company_id = request.data.get('company_id')
        rfp_id = request.data.get('rfp_id')

        qs = Message.objects.filter(is_read=False).exclude(sender=user)

        if rfp_id:
            qs = qs.filter(rfp_id=rfp_id)

        if company_id:
            comp = Company.objects.filter(id=company_id).first()
            company_user_ids = set()
            if comp:
                company_user_ids = set(CompanyMember.objects.filter(company=comp).values_list('user_id', flat=True))
                if comp.creator_id:
                    company_user_ids.add(comp.creator_id)

            qs.filter(Q(company_id=company_id) | Q(sender_id__in=company_user_ids)).update(is_read=True)

        if sender_id:
            qs.filter(sender_id=sender_id).update(is_read=True)

        return Response({"message": "Messages marked as read"}, status=status.HTTP_200_OK)

        return Response({"message": "Messages marked as read"}, status=status.HTTP_200_OK)


class PublicCompanyProfileView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request, public_id):
        company = None
        
        # 1. Try matching public_id (UUID or string)
        try:
            company = Company.objects.filter(public_id=public_id).first()
        except (ValidationError, ValueError, TypeError):
            pass
        
        # 2. If not found and public_id is numeric, try matching primary key id
        if not company and str(public_id).isdigit():
            company = Company.objects.filter(id=int(public_id)).first()

        # 3. If not found, try matching company_id (e.g. CMP-00001)
        if not company:
            company = Company.objects.filter(company_id=public_id).first()

        if company:
            if not company.public_id:
                import uuid
                company.public_id = uuid.uuid4()
                company.save(update_fields=['public_id'])

            serializer = PublicCompanySerializer(company, context={'request': request})
            return Response(serializer.data)
            
        return Response({"error": "Company not found"}, status=status.HTTP_404_NOT_FOUND)


class CompanyReviewViewSet(viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]
    serializer_class = CompanyReviewSerializer
    queryset = CompanyReview.objects.all().order_by('-created_at')

    def get_queryset(self):
        queryset = super().get_queryset()
        company_id = self.request.query_params.get('company_id')
        if company_id:
            queryset = queryset.filter(company_id=company_id)
        return queryset

    def perform_create(self, serializer):
        company_id = self.request.data.get('company') or self.request.data.get('company_id')
        company = None
        if company_id:
            company = Company.objects.filter(id=company_id).first()

        company_name = self.request.data.get('company_name', '').strip()
        if not company_name and company:
            company_name = company.name
        elif company_name and not company:
            company = Company.objects.filter(name__iexact=company_name).first()

        rfp_interest_id = self.request.data.get('rfp_interest')
        rfp_interest = None
        if rfp_interest_id:
            rfp_interest = RFPInterest.objects.filter(id=rfp_interest_id).first()
            if rfp_interest and not company:
                candidate_user = rfp_interest.user
                company = Company.objects.filter(creator=candidate_user, is_active=True).first()
                if not company:
                    membership = CompanyMember.objects.filter(user=candidate_user, company__is_active=True).first()
                    if membership:
                        company = membership.company
        review = serializer.save(reviewer=self.request.user, company=company, company_name=company_name, rfp_interest=rfp_interest)
        log_user_activity(self.request, self.request.user, "REVIEW_POST", f"Posted review for company: {company.name if company else company_name}")

    @action(detail=True, methods=['post'], permission_classes=[permissions.IsAuthenticated])
    def flag(self, request, pk=None):
        review = self.get_object()
        review.is_flagged = True
        review.flag_status = 'unresolved'
        reason = request.data.get('reason', '')
        if reason:
            if review.flag_reason:
                review.flag_reason += f"\n- {request.user.email}: {reason}"
            else:
                review.flag_reason = f"- {request.user.email}: {reason}"
        review.flagged_by.add(request.user)
        review.save()

        # Notify admins about the new flag activity
        sender_name = f"{request.user.first_name} {request.user.last_name}".strip() or request.user.email
        admin_users = User.objects.filter(Q(is_staff=True) | Q(is_superuser=True))
        for admin in admin_users:
            Notification.objects.create(
                recipient=admin,
                sender=request.user,
                message=f"🚩 New flag on Company Review by {sender_name}: '{reason[:40]}'",
                target_url="/admin?tab=flagged_reviews"
            )

        return Response({"message": "Review flagged successfully"}, status=status.HTTP_200_OK)


class FreelancerReviewViewSet(viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]
    serializer_class = FreelancerReviewSerializer
    queryset = FreelancerReview.objects.all().order_by('-created_at')

    def get_queryset(self):
        queryset = super().get_queryset()
        freelancer_id = self.request.query_params.get('freelancer_id')
        if freelancer_id:
            queryset = queryset.filter(freelancer_id=freelancer_id)
        return queryset

    def perform_create(self, serializer):
        freelancer_id = self.request.data.get('freelancer')
        freelancer = User.objects.get(id=freelancer_id)
        rfp_interest_id = self.request.data.get('rfp_interest')
        rfp_interest = None
        if rfp_interest_id:
            rfp_interest = RFPInterest.objects.filter(id=rfp_interest_id).first()
        review = serializer.save(reviewer=self.request.user, freelancer=freelancer, rfp_interest=rfp_interest)
        log_user_activity(self.request, self.request.user, "REVIEW_POST", f"Posted review for freelancer: {freelancer.email}")

    @action(detail=True, methods=['post'], permission_classes=[permissions.IsAuthenticated])
    def flag(self, request, pk=None):
        review = self.get_object()
        review.is_flagged = True
        review.flag_status = 'unresolved'
        reason = request.data.get('reason', '')
        if reason:
            if review.flag_reason:
                review.flag_reason += f"\n- {request.user.email}: {reason}"
            else:
                review.flag_reason = f"- {request.user.email}: {reason}"
        review.flagged_by.add(request.user)
        review.save()

        # Notify admins about the new flag activity
        sender_name = f"{request.user.first_name} {request.user.last_name}".strip() or request.user.email
        admin_users = User.objects.filter(Q(is_staff=True) | Q(is_superuser=True))
        for admin in admin_users:
            Notification.objects.create(
                recipient=admin,
                sender=request.user,
                message=f"🚩 New flag on Freelancer Review by {sender_name}: '{reason[:40]}'",
                target_url="/admin?tab=flagged_reviews"
            )

        return Response({"message": "Review flagged successfully"}, status=status.HTTP_200_OK)


class AdminFlaggedReviewsView(APIView):
    permission_classes = [permissions.IsAdminUser]

    def get(self, request):
        status_filter = request.query_params.get('status', 'all')
        
        def get_filtered_queryset(model):
            if status_filter == 'unresolved':
                return model.objects.filter(Q(is_flagged=True) | Q(flagged_by__isnull=False)).distinct().order_by('-created_at')
            elif status_filter == 'resolved':
                return model.objects.filter(is_flagged=False, flag_status='resolved').order_by('-created_at')
            else:  # 'all'
                return model.objects.filter(Q(is_flagged=True) | Q(flagged_by__isnull=False) | Q(flag_status='resolved')).distinct().order_by('-created_at')

        def build_flagged_users_list(item, admin_user):
            users_data = []
            reason_lines = (item.flag_reason or '').split('\n')
            admin_ids = set(User.objects.filter(Q(is_staff=True) | Q(is_superuser=True)).values_list('id', flat=True))
            if admin_user and admin_user.id:
                admin_ids.add(admin_user.id)

            item_company_id = getattr(item, 'company_id', None)
            if not item_company_id and hasattr(item, 'company') and item.company:
                item_company_id = item.company.id

            item_company_name = item.company.name if (hasattr(item, 'company') and item.company) else getattr(item, 'subject_name', '')

            for u in item.flagged_by.all():
                name = f"{u.first_name} {u.last_name}".strip() or u.email
                user_reason = ""
                for line in reason_lines:
                    if u.email in line:
                        user_reason = line.split(':', 1)[1].strip() if ':' in line else line.strip()
                        break
                
                u_company = Company.objects.filter(Q(creator=u) | Q(members=u)).distinct().first()
                u_company_id = u_company.id if u_company else None
                u_company_name = u_company.name if u_company else None

                # Check if admin sent message to u or company FIRST
                admin_sent_msg = Message.objects.filter(sender_id__in=admin_ids).filter(
                    Q(recipient=u) | (Q(company_id=item_company_id) if item_company_id else Q(pk__in=[]))
                ).exists()
                
                # Check if u or company replied to admin AFTER admin reached out
                user_reply_messages = Message.objects.filter(
                    Q(sender=u) | (Q(company_id=item_company_id) if item_company_id else Q(pk__in=[])),
                    recipient_id__in=admin_ids
                )

                has_reply = admin_sent_msg and user_reply_messages.exists()
                unread_reply_count = user_reply_messages.filter(is_read=False).count() if admin_sent_msg else 0

                users_data.append({
                    'user_id': u.id,
                    'company_id': item_company_id,
                    'user_company_id': u_company_id,
                    'user_company_name': u_company_name,
                    'flagged_company_id': item_company_id,
                    'flagged_company_name': item_company_name,
                    'email': u.email,
                    'name': name,
                    'reason': user_reason or item.flag_reason or 'Flagged by user',
                    'has_reply': has_reply,
                    'unread_reply_count': unread_reply_count,
                })
            return users_data

        company_reviews = get_filtered_queryset(CompanyReview)
        freelancer_reviews = get_filtered_queryset(FreelancerReview)
        flagged_jobs = get_filtered_queryset(JobOpening)
        flagged_rfps = get_filtered_queryset(RFP)

        results = []
        for r in company_reviews:
            reviewer_email = r.reviewer.email if r.reviewer else ""
            reviewer_name = (f"{r.reviewer.first_name} {r.reviewer.last_name}".strip() or r.reviewer.email) if r.reviewer else "Anonymous"
            subject_name = r.company.name if r.company else (r.company_name or "")
            flagged_users = build_flagged_users_list(r, request.user)
            has_reply = any(fu['has_reply'] for fu in flagged_users)
            unread_replies_count = sum(fu['unread_reply_count'] for fu in flagged_users)

            owner_user = r.company.creator if (r.company and r.company.creator) else r.reviewer
            owner_id = owner_user.id if owner_user else None
            owner_name = (f"{owner_user.first_name} {owner_user.last_name}".strip() or owner_user.email) if owner_user else "Company Owner"
            owner_email = owner_user.email if owner_user else ""

            results.append({
                'id': r.id,
                'custom_id': r.review_id,
                'review_type': 'company',
                'reviewer_email': reviewer_email,
                'reviewer_name': reviewer_name,
                'subject_name': subject_name,
                'owner_id': owner_id,
                'owner_name': owner_name,
                'owner_email': owner_email,
                'company_id': r.company.id if r.company else None,
                'rating': r.rating,
                'review_text': r.review_text,
                'created_at': r.created_at,
                'flag_reason': r.flag_reason or '',
                'is_flagged': r.is_flagged or r.flagged_by.exists(),
                'flags_count': r.flagged_by.count() or (1 if r.is_flagged else 0),
                'flagged_users': flagged_users,
                'has_reply': has_reply,
                'unread_replies_count': unread_replies_count,
                'flag_status': 'resolved' if (r.flag_status == 'resolved' and not r.is_flagged and not r.flagged_by.exists()) else 'unresolved'
            })

        for r in freelancer_reviews:
            reviewer_email = r.reviewer.email if r.reviewer else ""
            reviewer_name = (f"{r.reviewer.first_name} {r.reviewer.last_name}".strip() or r.reviewer.email) if r.reviewer else "Anonymous"
            subject_name = (f"{r.freelancer.first_name} {r.freelancer.last_name}".strip() or r.freelancer.email) if r.freelancer else "Unknown Freelancer"
            flagged_users = build_flagged_users_list(r, request.user)
            has_reply = any(fu['has_reply'] for fu in flagged_users)
            unread_replies_count = sum(fu['unread_reply_count'] for fu in flagged_users)

            owner_user = r.freelancer
            owner_id = owner_user.id if owner_user else None
            owner_name = (f"{owner_user.first_name} {owner_user.last_name}".strip() or owner_user.email) if owner_user else "Freelancer"
            owner_email = owner_user.email if owner_user else ""

            results.append({
                'id': r.id,
                'custom_id': r.review_id,
                'review_type': 'freelancer',
                'reviewer_email': reviewer_email,
                'reviewer_name': reviewer_name,
                'subject_name': subject_name,
                'owner_id': owner_id,
                'owner_name': owner_name,
                'owner_email': owner_email,
                'company_id': None,
                'rating': r.rating,
                'review_text': r.review_text,
                'created_at': r.created_at,
                'flag_reason': r.flag_reason or '',
                'is_flagged': r.is_flagged or r.flagged_by.exists(),
                'flags_count': r.flagged_by.count() or (1 if r.is_flagged else 0),
                'flagged_users': flagged_users,
                'has_reply': has_reply,
                'unread_replies_count': unread_replies_count,
                'flag_status': 'resolved' if (r.flag_status == 'resolved' and not r.is_flagged and not r.flagged_by.exists()) else 'unresolved'
            })

        for j in flagged_jobs:
            reviewer_email = j.company.creator.email if (j.company and j.company.creator) else ""
            subject_name = f"{j.title} at {j.company.name}" if j.company else j.title
            flagged_users = build_flagged_users_list(j, request.user)
            has_reply = any(fu['has_reply'] for fu in flagged_users)
            unread_replies_count = sum(fu['unread_reply_count'] for fu in flagged_users)

            owner_user = j.company.creator if (j.company and j.company.creator) else None
            owner_id = owner_user.id if owner_user else None
            owner_name = (f"{owner_user.first_name} {owner_user.last_name}".strip() or owner_user.email) if owner_user else "Job Poster"
            owner_email = owner_user.email if owner_user else ""

            results.append({
                'id': j.id,
                'custom_id': j.job_id,
                'review_type': 'job',
                'title': j.title,
                'reviewer_email': reviewer_email,
                'reviewer_name': "System Job",
                'subject_name': subject_name,
                'company_name': j.company.name if j.company else "",
                'location': j.location or "",
                'job_type': j.get_job_type_display() if hasattr(j, 'get_job_type_display') else j.job_type,
                'salary_range': j.salary_range or "",
                'requirements': j.requirements or "",
                'owner_id': owner_id,
                'owner_name': owner_name,
                'owner_email': owner_email,
                'company_id': j.company.id if j.company else None,
                'rating': None,
                'review_text': j.description,
                'created_at': j.created_at,
                'flag_reason': j.flag_reason or '',
                'is_flagged': j.is_flagged or j.flagged_by.exists(),
                'flags_count': j.flagged_by.count() or (1 if j.is_flagged else 0),
                'flagged_users': flagged_users,
                'has_reply': has_reply,
                'unread_replies_count': unread_replies_count,
                'flag_status': 'resolved' if (j.flag_status == 'resolved' and not j.is_flagged and not j.flagged_by.exists()) else 'unresolved'
            })

        for rfp in flagged_rfps:
            reviewer_email = rfp.company.creator.email if (rfp.company and rfp.company.creator) else ""
            subject_name = f"{rfp.title} by {rfp.company.name}" if rfp.company else rfp.title
            flagged_users = build_flagged_users_list(rfp, request.user)
            has_reply = any(fu['has_reply'] for fu in flagged_users)
            unread_replies_count = sum(fu['unread_reply_count'] for fu in flagged_users)

            owner_user = rfp.company.creator if (rfp.company and rfp.company.creator) else None
            owner_id = owner_user.id if owner_user else None
            owner_name = (f"{owner_user.first_name} {owner_user.last_name}".strip() or owner_user.email) if owner_user else "RFP Poster"
            owner_email = owner_user.email if owner_user else ""

            results.append({
                'id': rfp.id,
                'custom_id': rfp.rfp_id,
                'review_type': 'rfp',
                'title': rfp.title,
                'reviewer_email': reviewer_email,
                'reviewer_name': "System RFP",
                'subject_name': subject_name,
                'company_name': rfp.company.name if rfp.company else "",
                'budget': getattr(rfp, 'budget', ''),
                'location': getattr(rfp, 'location', ''),
                'owner_id': owner_id,
                'owner_name': owner_name,
                'owner_email': owner_email,
                'company_id': rfp.company.id if rfp.company else None,
                'rating': None,
                'review_text': rfp.description,
                'created_at': rfp.created_at,
                'flag_reason': rfp.flag_reason or '',
                'is_flagged': rfp.is_flagged or rfp.flagged_by.exists(),
                'flags_count': rfp.flagged_by.count() or (1 if rfp.is_flagged else 0),
                'flagged_users': flagged_users,
                'has_reply': has_reply,
                'unread_replies_count': unread_replies_count,
                'flag_status': 'resolved' if (rfp.flag_status == 'resolved' and not rfp.is_flagged and not rfp.flagged_by.exists()) else 'unresolved'
            })

        results.sort(key=lambda x: x['created_at'], reverse=True)
        return Response(results, status=status.HTTP_200_OK)

    def post(self, request):
        review_id = request.data.get('review_id')
        review_type = request.data.get('review_type')
        action = request.data.get('action')

        if not review_id or not review_type or not action:
            return Response({"error": "review_id, review_type, and action are required"}, status=status.HTTP_400_BAD_REQUEST)

        if review_type == 'company':
            model = CompanyReview
        elif review_type == 'freelancer':
            model = FreelancerReview
        elif review_type == 'job':
            model = JobOpening
        elif review_type == 'rfp':
            model = RFP
        else:
            return Response({"error": "Invalid review_type"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            review = model.objects.get(id=review_id)
        except model.DoesNotExist:
            return Response({"error": "Item not found"}, status=status.HTTP_404_NOT_FOUND)

        if action == 'dismiss':
            review.is_flagged = False
            review.flag_status = 'resolved'
            review.flagged_by.clear()
            review.save()
            return Response({"message": "Flag dismissed successfully"}, status=status.HTTP_200_OK)

        elif action == 'edit':
            if review_type in ['company', 'freelancer']:
                review_text = request.data.get('review_text')
                rating = request.data.get('rating')
                if review_text is not None:
                    review.review_text = review_text
                if rating is not None:
                    try:
                        review.rating = int(rating)
                    except ValueError:
                        return Response({"error": "Invalid rating"}, status=status.HTTP_400_BAD_REQUEST)
            elif review_type in ['job', 'rfp']:
                description = request.data.get('review_text')
                if description is not None:
                    review.description = description
            
            review.is_flagged = False
            review.flag_status = 'resolved'
            review.save()
            return Response({"message": "Content edited and unflagged successfully"}, status=status.HTTP_200_OK)

        elif action == 'reopen':
            review.is_flagged = True
            review.flag_status = 'unresolved'
            review.save()
            return Response({"message": "Flag reopened successfully"}, status=status.HTTP_200_OK)

        elif action == 'delete':
            review.delete()
            return Response({"message": "Item deleted successfully"}, status=status.HTTP_200_OK)

        else:
            return Response({"error": "Invalid action"}, status=status.HTTP_400_BAD_REQUEST)


class CompanyFAQViewSet(viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = CompanyFAQSerializer

    def get_queryset(self):
        queryset = CompanyFAQ.objects.all()
        company_id = self.request.query_params.get('company_id')
        if company_id:
            queryset = queryset.filter(company_id=company_id)
        return queryset.order_by('created_at')

    def check_company_access(self, company):
        if not can_manage_company_profile(self.request.user, company):
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied("You do not have permission to manage this company's FAQs.")

    def perform_create(self, serializer):
        company = serializer.validated_data.get('company')
        self.check_company_access(company)
        serializer.save()

    def perform_update(self, serializer):
        company = self.get_object().company
        self.check_company_access(company)
        serializer.save()

    def perform_destroy(self, instance):
        self.check_company_access(instance.company)
        instance.delete()


class CompanyMediaViewSet(viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]
    serializer_class = CompanyMediaSerializer

    def get_queryset(self):
        queryset = CompanyMedia.objects.all()
        company_id = self.request.query_params.get('company_id')
        if company_id:
            queryset = queryset.filter(company_id=company_id)
        return queryset.order_by('-created_at')

    def check_company_access(self, company):
        if not can_manage_company_profile(self.request.user, company):
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied("You do not have permission to manage this company's media items.")

    def perform_create(self, serializer):
        company = serializer.validated_data.get('company')
        self.check_company_access(company)
        serializer.save()

    def perform_update(self, serializer):
        company = self.get_object().company
        self.check_company_access(company)
        serializer.save()

    def perform_destroy(self, instance):
        self.check_company_access(instance.company)
        instance.delete()


import os
import requests
from django.conf import settings

class AIEnhanceView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        text = (request.data.get('text') or '').strip()
        context_label = (request.data.get('context') or '').strip()
        if not text:
            return Response({"error": "No text provided"}, status=status.HTTP_400_BAD_REQUEST)

        api_key = (
            os.environ.get('AI_API_KEY')
            or getattr(settings, 'AI_API_KEY', None)
            or os.environ.get('OPENAI_API_KEY')
        )
        model_name = (
            os.environ.get('AI_MODEL')
            or getattr(settings, 'AI_MODEL', None)
            or os.environ.get('OPENAI_MODEL')
            or 'gpt-6-luna'
        )
        base_url = (
            os.environ.get('AI_API_BASE_URL')
            or getattr(settings, 'AI_API_BASE_URL', None)
            or os.environ.get('OPENAI_BASE_URL')
            or 'https://api.openai.com/v1'
        ).rstrip('/')

        if not api_key or api_key == 'your_gpt_6_luna_api_key_here':
            return Response(
                {"error": "AI API key is not configured."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        try:
            url = f"{base_url}/chat/completions"
            headers = {
                'Content-Type': 'application/json',
                'Authorization': f'Bearer {api_key}',
            }
            context_hint = f" Context: this text is for a '{context_label}' field on a professional B2B/talent platform." if context_label else ""
            system_prompt = (
                "You are a professional editor. Rewrite, format, correct grammatical/spelling errors, "
                "and enhance the user's text to make it sound professional, polished, and compelling, "
                "while keeping its original meaning and length reasonably similar. "
                "Avoid adding any introductory or concluding comments, and do not wrap the output in markdown code blocks. "
                f"Return ONLY the enhanced text.{context_hint}"
            )
            payload = {
                "model": model_name,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": text},
                ],
            }
            response = requests.post(url, json=payload, headers=headers, timeout=20)
            if response.status_code == 200:
                data = response.json()
                enhanced = (
                    data.get('choices', [{}])[0]
                    .get('message', {})
                    .get('content', '')
                    .strip()
                )
                if enhanced:
                    if enhanced.startswith("```") and enhanced.endswith("```"):
                        lines = enhanced.split('\n')
                        if len(lines) > 2:
                            enhanced = '\n'.join(lines[1:-1]).strip()
                    return Response(
                        {"enhanced_text": enhanced, "model": model_name},
                        status=status.HTTP_200_OK,
                    )
                return Response(
                    {"error": "AI returned an empty response."},
                    status=status.HTTP_502_BAD_GATEWAY,
                )
            print(f"AI Enhance ({model_name}) error {response.status_code}: {response.text[:300]}")
            return Response(
                {"error": "AI service returned an error.", "detail": response.text[:200]},
                status=status.HTTP_502_BAD_GATEWAY,
            )
        except Exception as e:
            print(f"AI Enhance ({model_name}) exception: {e}")
            return Response(
                {"error": "Failed to reach AI service."},
                status=status.HTTP_502_BAD_GATEWAY,
            )


class PublicStatsView(APIView):
    """Returns key public platform statistics (companies, users, RFPs) and random user avatars for auth and landing pages."""
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        import random

        # Prioritize users with uploaded profile pictures
        users_with_pic = list(
            User.objects.filter(
                profile__profile_picture__isnull=False
            ).exclude(profile__profile_picture='').select_related('profile')
        )

        if len(users_with_pic) >= 4:
            selected_users = random.sample(users_with_pic, 4)
        else:
            selected_users = list(users_with_pic)
            needed = 4 - len(selected_users)
            other_users = list(
                User.objects.exclude(id__in=[u.id for u in selected_users]).select_related('profile')
            )
            if other_users:
                selected_users.extend(random.sample(other_users, min(needed, len(other_users))))

        random_users = []
        for u in selected_users:
            pic_url = None
            if hasattr(u, 'profile') and u.profile and u.profile.profile_picture:
                try:
                    pic_url = request.build_absolute_uri(u.profile.profile_picture.url)
                except Exception:
                    pic_url = u.profile.profile_picture.url

            full_name = f"{u.first_name} {u.last_name}".strip() or u.email.split('@')[0]
            initials = (
                (u.first_name[:1] + u.last_name[:1]).upper()
                if (u.first_name and u.last_name)
                else u.email[:2].upper()
            )
            random_users.append({
                "id": u.id,
                "name": full_name,
                "profile_picture": pic_url,
                "initials": initials,
            })

        return Response({
            "total_companies": Company.objects.count(),
            "total_users": User.objects.count(),
            "total_rfps": RFP.objects.count(),
            "random_users": random_users,
        }, status=status.HTTP_200_OK)


class AdminStatsView(APIView):
    """Returns key platform statistics for the admin dashboard."""
    permission_classes = [permissions.IsAdminUser]

    def get(self, request):
        total_users = User.objects.count()
        total_companies = Company.objects.count()
        active_jobs = JobOpening.objects.filter(is_active=True).count()
        total_rfps = RFP.objects.count()
        flagged_count = (
            CompanyReview.objects.filter(Q(is_flagged=True) | Q(flagged_by__isnull=False)).distinct().count() +
            FreelancerReview.objects.filter(Q(is_flagged=True) | Q(flagged_by__isnull=False)).distinct().count() +
            JobOpening.objects.filter(Q(is_flagged=True) | Q(flagged_by__isnull=False)).distinct().count() +
            RFP.objects.filter(Q(is_flagged=True) | Q(flagged_by__isnull=False)).distinct().count()
        )
        total_feed_posts = FeedPost.objects.count()
        total_feed_comments = FeedComment.objects.count()
        feed_action_types = [
            'POST_CREATE', 'POST_UPDATE', 'POST_DELETE',
            'POST_LIKE', 'POST_UNLIKE',
            'COMMENT_CREATE', 'COMMENT_UPDATE', 'COMMENT_DELETE',
            'COMMENT_LIKE', 'COMMENT_UNLIKE',
        ]
        total_feed_logs = UserActivityLog.objects.filter(action_type__in=feed_action_types).count()

        return Response({
            "total_users": total_users,
            "total_companies": total_companies,
            "active_jobs": active_jobs,
            "total_rfps": total_rfps,
            "flagged_count": flagged_count,
            "total_feed_posts": total_feed_posts,
            "total_feed_comments": total_feed_comments,
            "total_feed_logs": total_feed_logs,
        }, status=status.HTTP_200_OK)


class AdminUsersListView(APIView):
    permission_classes = [permissions.IsAdminUser]

    def get(self, request):
        query = request.query_params.get('q', '').strip()
        status_filter = request.query_params.get('status', 'all').lower().strip()
        
        thirty_days_ago = timezone.now() - datetime.timedelta(days=30)
        
        users = User.objects.all().order_by('-date_joined')
        
        if status_filter == 'active':
            users = users.filter(
                is_active=True
            ).filter(
                Q(last_login__gte=thirty_days_ago) |
                Q(last_login__isnull=True, date_joined__gte=thirty_days_ago)
            )
        elif status_filter == 'inactive':
            users = users.filter(
                Q(is_active=False) |
                Q(last_login__lt=thirty_days_ago) |
                Q(last_login__isnull=True, date_joined__lt=thirty_days_ago)
            )

        if query:
            users = users.filter(
                Q(email__icontains=query) |
                Q(first_name__icontains=query) |
                Q(last_name__icontains=query) |
                Q(phone_number__icontains=query)
            )
        
        data = []
        for u in users[:100]:
            user_type = 'Admin' if u.is_staff else 'User'
            try:
                if hasattr(u, 'profile') and u.profile and getattr(u.profile, 'is_freelancer', False):
                    user_type = 'Freelancer'
            except Exception:
                pass

            has_recent_activity = False
            if u.last_login and u.last_login >= thirty_days_ago:
                has_recent_activity = True
            elif not u.last_login and u.date_joined and u.date_joined >= thirty_days_ago:
                has_recent_activity = True

            is_user_active = bool(u.is_active and has_recent_activity)

            data.append({
                'id': u.id,
                'email': u.email,
                'first_name': u.first_name,
                'last_name': u.last_name,
                'user_type': user_type,
                'phone_number': u.phone_number,
                'is_active': u.is_active,
                'is_user_active': is_user_active,
                'is_staff': u.is_staff,
                'date_joined': u.date_joined,
                'last_login': u.last_login,
            })
        return Response(data, status=status.HTTP_200_OK)


class AdminCompaniesListView(APIView):
    permission_classes = [permissions.IsAdminUser]

    def get(self, request):
        query = request.query_params.get('q', '').strip()
        status_param = request.query_params.get('status', 'all').strip().lower()
        companies = Company.objects.all().order_by('-created_at')
        if query:
            companies = companies.filter(
                Q(name__icontains=query) |
                Q(company_id__icontains=query) |
                Q(industry__icontains=query) |
                Q(location__icontains=query)
            )

        thirty_days_ago = timezone.now() - datetime.timedelta(days=30)
        data = []
        for c in companies:
            recent_jobs = c.job_openings.filter(created_at__gte=thirty_days_ago).count()
            recent_rfps = c.rfps.filter(created_at__gte=thirty_days_ago).count()
            is_recently_active = (recent_jobs > 0 or recent_rfps > 0)

            if status_param == 'active' and not is_recently_active:
                continue
            if status_param == 'inactive' and is_recently_active:
                continue

            data.append({
                'id': c.id,
                'name': c.name,
                'company_id': c.company_id,
                'public_id': str(c.public_id),
                'tagline': c.tagline,
                'industry': c.industry,
                'location': c.location,
                'creator_email': c.creator.email if c.creator else None,
                'total_jobs': c.job_openings.count(),
                'total_rfps': c.rfps.count(),
                'members_count': c.members.count(),
                'is_recently_active': is_recently_active,
                'last_activity_date': c.last_activity_date,
                'recent_jobs': recent_jobs,
                'recent_rfps': recent_rfps,
                'created_at': c.created_at,
            })
            if len(data) >= 100:
                break
        return Response(data, status=status.HTTP_200_OK)



class AdminJobsListView(APIView):
    permission_classes = [permissions.IsAdminUser]

    def get(self, request):
        query = request.query_params.get('q', '').strip()
        jobs = JobOpening.objects.select_related('company').all().order_by('-created_at')
        if query:
            jobs = jobs.filter(
                Q(title__icontains=query) |
                Q(job_id__icontains=query) |
                Q(company__name__icontains=query) |
                Q(location__icontains=query)
            )

        data = []
        for j in jobs[:100]:
            data.append({
                'id': j.id,
                'job_id': getattr(j, 'job_id', None),
                'title': j.title,
                'company_name': j.company.name if j.company else '',
                'company_id': j.company.id if j.company else None,
                'company_public_id': str(j.company.public_id) if j.company else None,
                'job_type': j.get_job_type_display() if hasattr(j, 'get_job_type_display') else j.job_type,
                'category': getattr(j, 'category', None) or '',
                'location': j.location,
                'salary_range': j.salary_range,
                'is_active': j.is_active,
                'is_frozen': getattr(j, 'is_frozen', False),
                'is_flagged': j.is_flagged or j.flagged_by.exists(),
                'applications_count': j.applications.count(),
                'created_at': j.created_at,
            })
        return Response(data, status=status.HTTP_200_OK)


class AdminRFPsListView(APIView):
    permission_classes = [permissions.IsAdminUser]

    def get(self, request):
        query = request.query_params.get('q', '').strip()
        rfps = RFP.objects.select_related('company').all().order_by('-created_at')
        if query:
            rfps = rfps.filter(
                Q(title__icontains=query) |
                Q(rfp_id__icontains=query) |
                Q(company__name__icontains=query) |
                Q(category__icontains=query)
            )

        data = []
        for r in rfps[:100]:
            data.append({
                'id': r.id,
                'rfp_id': r.rfp_id,
                'title': r.title,
                'company_name': r.company.name if r.company else '',
                'company_id': r.company.id if r.company else None,
                'company_public_id': str(r.company.public_id) if r.company else None,
                'category': r.category,
                'sub_category': r.sub_category,
                'budget': r.budget,
                'deadline': r.deadline,
                'is_active': r.is_active,
                'is_flagged': r.is_flagged or r.flagged_by.exists(),
                'interests_count': r.interests.count(),
                'created_at': r.created_at,
            })
        return Response(data, status=status.HTTP_200_OK)


class UserActivityLogCreateView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        action_type = request.data.get('action_type', 'OTHER')
        action_title = request.data.get('action_title', 'User action')
        details = request.data.get('details', {})

        log_user_activity(
            request=request,
            user=request.user,
            action_type=action_type,
            action_title=action_title,
            details=details
        )
        return Response({"message": "Activity logged successfully"}, status=status.HTTP_201_CREATED)


class AdminUserLogsListView(APIView):
    permission_classes = [permissions.IsAdminUser]

    def get(self, request):
        query = request.query_params.get('q', '').strip()
        user_id = request.query_params.get('user_id', '').strip()
        action_type = request.query_params.get('action_type', '').strip()
        date_range = request.query_params.get('date_range', '').strip()
        ip_address = request.query_params.get('ip_address', '').strip()

        logs = UserActivityLog.objects.select_related('user').all().order_by('-created_at')

        # User search (by ID, Name, Email, or IP)
        if query:
            if query.isdigit():
                logs = logs.filter(
                    Q(user__id=int(query)) |
                    Q(user_email__icontains=query) |
                    Q(user_name__icontains=query) |
                    Q(action_title__icontains=query) |
                    Q(ip_address__icontains=query)
                )
            else:
                logs = logs.filter(
                    Q(user_name__icontains=query) |
                    Q(user_email__icontains=query) |
                    Q(action_title__icontains=query) |
                    Q(ip_address__icontains=query)
                )

        if user_id and user_id.isdigit():
            logs = logs.filter(user__id=int(user_id))

        if action_type and action_type != 'all':
            logs = logs.filter(action_type=action_type)

        if ip_address:
            logs = logs.filter(ip_address__icontains=ip_address)

        if date_range and date_range != 'all':
            now = timezone.now()
            if date_range == 'today':
                logs = logs.filter(created_at__gte=now.replace(hour=0, minute=0, second=0, microsecond=0))
            elif date_range == '7d':
                logs = logs.filter(created_at__gte=now - datetime.timedelta(days=7))
            elif date_range == '30d':
                logs = logs.filter(created_at__gte=now - datetime.timedelta(days=30))

        # System-wide overall stats (independent of active search / filter)
        all_logs = UserActivityLog.objects.all()
        total_logs = all_logs.count()
        total_filtered = logs.count()
        login_count = all_logs.filter(action_type='LOGIN').count()
        job_count = all_logs.filter(action_type__in=['JOB_APPLY', 'JOB_CREATE', 'JOB_UPDATE']).count()
        rfp_count = all_logs.filter(action_type__in=['RFP_CREATE', 'RFP_UPDATE', 'RFP_INTEREST']).count()
        switch_count = all_logs.filter(action_type__in=['PROFILE_SWITCH', 'COMPANY_SWITCH']).count()
        feed_count = all_logs.filter(action_type__in=[
            'POST_CREATE', 'POST_UPDATE', 'POST_DELETE',
            'POST_LIKE', 'POST_UNLIKE',
            'COMMENT_CREATE', 'COMMENT_UPDATE', 'COMMENT_DELETE',
            'COMMENT_LIKE', 'COMMENT_UNLIKE'
        ]).count()
        unique_users = all_logs.values('user_email').distinct().count()

        serialized_logs = UserActivityLogSerializer(logs[:300], many=True, context={'request': request}).data

        return Response({
            'logs': serialized_logs,
            'stats': {
                'total_logs': total_logs,
                'total_filtered': total_filtered,
                'login_count': login_count,
                'job_count': job_count,
                'rfp_count': rfp_count,
                'switch_count': switch_count,
                'feed_count': feed_count,
                'unique_users': unique_users,
            }
        }, status=status.HTTP_200_OK)


class AdminFeedLogsListView(APIView):
    """
    Dedicated admin audit log endpoint for Feed posts, likes, and comments.
    Supports filtering by keyword search, user_id, post_id, category, action_type, and date range.
    """
    permission_classes = [permissions.IsAdminUser]

    FEED_ACTION_TYPES = [
        'POST_CREATE', 'POST_UPDATE', 'POST_DELETE',
        'POST_LIKE', 'POST_UNLIKE',
        'COMMENT_CREATE', 'COMMENT_UPDATE', 'COMMENT_DELETE',
        'COMMENT_LIKE', 'COMMENT_UNLIKE',
    ]
    POST_ACTIONS = ['POST_CREATE', 'POST_UPDATE', 'POST_DELETE']
    LIKE_ACTIONS = ['POST_LIKE', 'POST_UNLIKE', 'COMMENT_LIKE', 'COMMENT_UNLIKE']
    COMMENT_ACTIONS = ['COMMENT_CREATE', 'COMMENT_UPDATE', 'COMMENT_DELETE']

    def get(self, request):
        query = request.query_params.get('q', '').strip()
        user_id = request.query_params.get('user_id', '').strip()
        post_id = request.query_params.get('post_id', '').strip()
        category = request.query_params.get('category', 'all').strip().lower()
        action_type = request.query_params.get('action_type', 'all').strip()
        date_range = request.query_params.get('date_range', 'all').strip().lower()

        logs = UserActivityLog.objects.filter(
            action_type__in=self.FEED_ACTION_TYPES
        ).select_related('user', 'user__profile').order_by('-created_at')

        # Filter by broad category (posts, likes, comments)
        if category == 'posts':
            logs = logs.filter(action_type__in=self.POST_ACTIONS)
        elif category == 'likes':
            logs = logs.filter(action_type__in=self.LIKE_ACTIONS)
        elif category == 'comments':
            logs = logs.filter(action_type__in=self.COMMENT_ACTIONS)

        # Filter by specific action type
        if action_type and action_type != 'all':
            logs = logs.filter(action_type=action_type)

        # Filter by user
        if user_id and user_id.isdigit():
            logs = logs.filter(user__id=int(user_id))

        # Filter by post
        if post_id and post_id.isdigit():
            pid = int(post_id)
            logs = logs.filter(
                Q(details__post_id=pid) |
                Q(action_title__icontains=f"post #{pid}")
            )

        # Text search (by user name, email, action title, or IP)
        if query:
            logs = logs.filter(
                Q(user_name__icontains=query) |
                Q(user_email__icontains=query) |
                Q(action_title__icontains=query) |
                Q(ip_address__icontains=query)
            )

        # Date range filter
        if date_range and date_range != 'all':
            now = timezone.now()
            if date_range == 'today':
                logs = logs.filter(created_at__gte=now.replace(hour=0, minute=0, second=0, microsecond=0))
            elif date_range == '7d':
                logs = logs.filter(created_at__gte=now - datetime.timedelta(days=7))
            elif date_range == '30d':
                logs = logs.filter(created_at__gte=now - datetime.timedelta(days=30))

        # System-wide statistics for the feed audit panel
        all_feed_logs = UserActivityLog.objects.filter(action_type__in=self.FEED_ACTION_TYPES)
        total_filtered = logs.count()
        total_posts_created = all_feed_logs.filter(action_type='POST_CREATE').count()
        total_posts_deleted = all_feed_logs.filter(action_type='POST_DELETE').count()
        total_post_likes = all_feed_logs.filter(action_type='POST_LIKE').count()
        total_post_unlikes = all_feed_logs.filter(action_type='POST_UNLIKE').count()
        total_comments = all_feed_logs.filter(action_type='COMMENT_CREATE').count()
        total_comments_deleted = all_feed_logs.filter(action_type='COMMENT_DELETE').count()
        total_comment_likes = all_feed_logs.filter(action_type='COMMENT_LIKE').count()
        unique_users = all_feed_logs.values('user_email').distinct().count()

        serialized_logs = UserActivityLogSerializer(logs[:350], many=True, context={'request': request}).data

        return Response({
            'logs': serialized_logs,
            'stats': {
                'total_filtered': total_filtered,
                'total_logs': all_feed_logs.count(),
                'posts_created': total_posts_created,
                'posts_deleted': total_posts_deleted,
                'post_likes': total_post_likes,
                'post_unlikes': total_post_unlikes,
                'comments_created': total_comments,
                'comments_deleted': total_comments_deleted,
                'comment_likes': total_comment_likes,
                'unique_users': unique_users,
                'live_posts': FeedPost.objects.count(),
                'live_comments': FeedComment.objects.count(),
            }
        }, status=status.HTTP_200_OK)


class MyActivityAnalyticsView(APIView):
    """
    User-facing activity dashboard & analytics endpoint.
    Provides personal activity logs, daily trend timeseries for graphs,
    category distribution, active streak, and peak activity patterns.
    Strictly scoped to request.user.
    """
    permission_classes = [permissions.IsAuthenticated]

    CATEGORY_MAP = {
        'feed': [
            'POST_CREATE', 'POST_UPDATE', 'POST_DELETE',
            'POST_LIKE', 'POST_UNLIKE',
            'COMMENT_CREATE', 'COMMENT_UPDATE', 'COMMENT_DELETE',
            'COMMENT_LIKE', 'COMMENT_UNLIKE',
        ],
        'jobs': ['JOB_APPLY', 'JOB_CREATE', 'JOB_UPDATE'],
        'rfps': ['RFP_CREATE', 'RFP_UPDATE', 'RFP_INTEREST'],
        'account': ['LOGIN', 'LOGOUT', 'PROFILE_SWITCH', 'COMPANY_SWITCH', 'PROFILE_UPDATE'],
        'other': ['REVIEW_POST', 'PAGE_VIEW', 'OTHER'],
    }

    def get(self, request):
        user = request.user
        time_range = request.query_params.get('range', '30d').strip().lower()
        category = request.query_params.get('category', 'all').strip().lower()
        query = request.query_params.get('q', '').strip()

        base_logs = UserActivityLog.objects.filter(user=user)
        total_all_time = base_logs.count()

        now = timezone.now()
        num_days = 30
        if time_range == '7d':
            num_days = 7
            start_date = now - datetime.timedelta(days=7)
        elif time_range == '90d':
            num_days = 90
            start_date = now - datetime.timedelta(days=90)
        elif time_range == 'year':
            num_days = 365
            start_date = now - datetime.timedelta(days=365)
        elif time_range == 'all':
            num_days = 30
            start_date = None
        else: # 30d default
            num_days = 30
            start_date = now - datetime.timedelta(days=30)

        period_logs = base_logs
        if start_date:
            period_logs = period_logs.filter(created_at__gte=start_date)

        total_in_period = period_logs.count()

        # Category Breakdown in this period
        category_breakdown = {}
        for cat_key, actions in self.CATEGORY_MAP.items():
            category_breakdown[cat_key] = period_logs.filter(action_type__in=actions).count()

        # Daily trends for the chart
        # Generate continuous daily dates for smooth zero-gap timeseries
        graph_days = min(num_days, 90)
        graph_start_date = now - datetime.timedelta(days=graph_days)

        recent_daily_counts = dict(
            base_logs.filter(created_at__gte=graph_start_date)
            .annotate(date=TruncDate('created_at'))
            .values('date')
            .annotate(cnt=Count('id'))
            .values_list('date', 'cnt')
        )

        daily_trends = []
        peak_count = 0
        peak_date_str = None
        for i in range(graph_days - 1, -1, -1):
            d = (now - datetime.timedelta(days=i)).date()
            cnt = recent_daily_counts.get(d, 0)
            if cnt > peak_count:
                peak_count = cnt
                peak_date_str = d.strftime('%b %d, %Y')
            daily_trends.append({
                'date': d.isoformat(),
                'label': d.strftime('%b %d'),
                'day_name': d.strftime('%a'),
                'count': cnt
            })

        # Calculate Active Streak
        active_dates = set(
            base_logs.annotate(date=TruncDate('created_at'))
            .values_list('date', flat=True)
            .distinct()
        )
        streak = 0
        check_date = now.date()
        if check_date not in active_dates:
            check_date = check_date - datetime.timedelta(days=1)
        while check_date in active_dates:
            streak += 1
            check_date = check_date - datetime.timedelta(days=1)

        # Weekday & Hourly distributions (in local time)
        weekday_names = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
        weekday_map = {name: 0 for name in weekday_names}
        hourly_map = {h: 0 for h in range(24)}

        for ts in period_logs.values_list('created_at', flat=True)[:1000]:
            loc = timezone.localtime(ts)
            weekday_map[weekday_names[loc.weekday()]] += 1
            hourly_map[loc.hour] += 1

        most_active_hour = max(hourly_map, key=hourly_map.get) if any(hourly_map.values()) else 12
        formatted_peak_hour = f"{most_active_hour:02d}:00 - {(most_active_hour+1)%24:02d}:00"

        # Filter logs for user timeline
        filtered_logs = period_logs
        if category and category != 'all':
            if category in self.CATEGORY_MAP:
                filtered_logs = filtered_logs.filter(action_type__in=self.CATEGORY_MAP[category])
            elif category in dict(UserActivityLog.ACTION_TYPES):
                filtered_logs = filtered_logs.filter(action_type=category)

        if query:
            filtered_logs = filtered_logs.filter(
                Q(action_title__icontains=query) |
                Q(action_type__icontains=query)
            )

        serialized_timeline = UserActivityLogSerializer(
            filtered_logs.order_by('-created_at')[:200],
            many=True,
            context={'request': request}
        ).data

        top_cat = max(category_breakdown, key=category_breakdown.get) if any(category_breakdown.values()) else 'feed'

        return Response({
            'summary': {
                'total_all_time': total_all_time,
                'total_in_period': total_in_period,
                'active_streak_days': streak,
                'top_category': top_cat,
                'peak_day': peak_date_str or 'No activity yet',
                'peak_day_count': peak_count,
                'peak_hour_window': formatted_peak_hour,
            },
            'category_breakdown': category_breakdown,
            'daily_trends': daily_trends,
            'weekday_distribution': [{'day': k, 'count': v} for k, v in weekday_map.items()],
            'hourly_distribution': [{'hour': k, 'count': v} for k, v in hourly_map.items()],
            'logs': serialized_timeline,
            'total_filtered': filtered_logs.count(),
        }, status=status.HTTP_200_OK)



class LogoutView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        user = request.user if (request.user and request.user.is_authenticated) else None
        log_user_activity(
            request=request,
            user=user,
            action_type='LOGOUT',
            action_title='User logged out from platform',
            details={'logout_method': 'api'}
        )
        return Response({"message": "Successfully logged out"}, status=status.HTTP_200_OK)


from rest_framework.decorators import action

class FeedPostViewSet(viewsets.ModelViewSet):
    serializer_class = FeedPostSerializer
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]

    def get_queryset(self):
        user = self.request.user
        explore = self.request.query_params.get('explore', 'false').lower() == 'true'

        base_qs = FeedPost.objects.prefetch_related('media_files', 'likes', 'company_likes', 'comments')

        # Unauthenticated users see all posts
        if not user.is_authenticated or explore:
            return base_qs.order_by('-created_at')

        # Collect connected peer IDs (accepted connections)
        connected_rows = Connection.objects.filter(
            Q(sender=user, status='accepted') | Q(receiver=user, status='accepted')
        ).values_list('sender_id', 'receiver_id')
        peer_ids = set()
        for s, r in connected_rows:
            peer_ids.add(s if s != user.id else r)

        # Collect followed company IDs
        followed_company_ids = list(
            CompanyFollow.objects.filter(follower=user).values_list('company_id', flat=True)
        )

        # If user has no network yet, show all (onboarding experience)
        has_network = peer_ids or followed_company_ids
        if not has_network:
            return base_qs.order_by('-created_at')

        # Filter to own posts + peer posts + company posts
        return base_qs.filter(
            Q(author=user) |
            Q(author_id__in=peer_ids, company__isnull=True) |
            Q(company_id__in=followed_company_ids)
        ).distinct().order_by('-created_at')

    def perform_create(self, serializer):
        company_id = self.request.data.get('company_id')
        company = None
        if company_id:
            company = Company.objects.filter(id=company_id).first()

        files = self.request.FILES.getlist('media_files')
        if not files:
            files = self.request.FILES.getlist('media')

        # Prevent serializer from consuming/moving temp files before FeedPostMedia creates records
        if files and 'media' in serializer.validated_data:
            serializer.validated_data.pop('media')

        post = serializer.save(author=self.request.user, company=company)

        first_media_file_name = None
        for order, f in enumerate(files):
            media_item = FeedPostMedia.objects.create(post=post, file=f, order=order)
            if order == 0 and media_item.file:
                first_media_file_name = media_item.file.name

        # Backward compatibility: populate post.media with the first media file path
        if first_media_file_name:
            post.media.name = first_media_file_name
            post.save(update_fields=['media'])

        content_preview = (post.content or "").strip()
        if len(content_preview) > 60:
            content_preview = content_preview[:60] + "..."
        media_count = len(files) or (1 if post.media else 0)

        log_user_activity(
            request=self.request,
            user=self.request.user,
            action_type="POST_CREATE",
            action_title=f"Published feed post #{post.id}" + (f": \"{content_preview}\"" if content_preview else " (with media)"),
            details={
                "post_id": post.id,
                "content": post.content or "",
                "media_count": media_count,
                "has_media": bool(media_count > 0),
                "is_company": bool(company),
                "company_id": company.id if company else None,
                "company_name": company.name if company else None,
            }
        )

    def perform_update(self, serializer):
        instance = serializer.instance
        if instance.author != self.request.user and not self.request.user.is_staff:
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied("You can only edit your own posts.")
        post = serializer.save()
        content_preview = (post.content or "").strip()[:60]
        log_user_activity(
            request=self.request,
            user=self.request.user,
            action_type="POST_UPDATE",
            action_title=f"Updated feed post #{post.id}" + (f": \"{content_preview}\"" if content_preview else ""),
            details={
                "post_id": post.id,
                "content": post.content or "",
            }
        )

    def perform_destroy(self, instance):
        if instance.author != self.request.user and not self.request.user.is_staff:
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied("You can only delete your own posts.")
        post_id = instance.id
        author_email = instance.author.email
        content_preview = (instance.content or "").strip()[:60]
        is_admin = bool(self.request.user.is_staff and self.request.user != instance.author)
        instance.delete()
        log_user_activity(
            request=self.request,
            user=self.request.user,
            action_type="POST_DELETE",
            action_title=f"Deleted feed post #{post_id}" + (f": \"{content_preview}\"" if content_preview else "") + (" [Admin Action]" if is_admin else ""),
            details={
                "post_id": post_id,
                "author_email": author_email,
                "deleted_by": self.request.user.email,
                "is_admin_action": is_admin
            }
        )

    @action(detail=True, methods=['post'], permission_classes=[permissions.IsAuthenticated])
    def toggle_like(self, request, pk=None):
        post = self.get_object()
        user = request.user
        company_id = request.data.get('company_id') or request.query_params.get('company_id')

        active_company = None
        if company_id:
            active_company = Company.objects.filter(
                Q(creator=user) | Q(members=user) | Q(company_members__user=user),
                id=company_id
            ).distinct().first()
            if not active_company:
                return Response(
                    {"error": "You do not have permission to like on behalf of this company."},
                    status=status.HTTP_403_FORBIDDEN
                )

        if active_company:
            if post.company_likes.filter(id=active_company.id).exists():
                post.company_likes.remove(active_company)
                liked = False
                action_type = "POST_UNLIKE"
                action_title = f"Unliked feed post #{post.id} by {post.author.email} (as {active_company.name})"
            else:
                post.company_likes.add(active_company)
                liked = True
                action_type = "POST_LIKE"
                action_title = f"Liked feed post #{post.id} by {post.author.email} (as {active_company.name})"
        else:
            if post.likes.filter(id=user.id).exists():
                post.likes.remove(user)
                liked = False
                action_type = "POST_UNLIKE"
                action_title = f"Unliked feed post #{post.id} by {post.author.email}"
            else:
                post.likes.add(user)
                liked = True
                action_type = "POST_LIKE"
                action_title = f"Liked feed post #{post.id} by {post.author.email}"

        total_likes = post.likes.count() + post.company_likes.count()
        content_preview = (post.content or "").strip()[:60]
        log_details = {
            "post_id": post.id,
            "post_author_email": post.author.email,
            "post_author_id": post.author.id,
            "content_preview": content_preview,
            "liked": liked,
            "total_likes": total_likes,
        }
        if active_company:
            log_details["company_id"] = active_company.id
            log_details["company_name"] = active_company.name

        log_user_activity(
            request=request,
            user=user,
            action_type=action_type,
            action_title=action_title,
            details=log_details,
        )
        return Response({'liked': liked, 'likes_count': total_likes})


class FeedCommentViewSet(viewsets.ModelViewSet):
    serializer_class = FeedCommentSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        post_id = self.kwargs.get('post_pk')
        if post_id:
            return FeedComment.objects.filter(post_id=post_id).select_related(
                'author', 'author__profile', 'company', 'parent', 'parent__author', 'parent__company'
            ).prefetch_related('likes').order_by('created_at')
        return FeedComment.objects.none()

    def perform_create(self, serializer):
        post_id = self.kwargs.get('post_pk')
        post = FeedPost.objects.get(id=post_id)
        company_id = self.request.data.get('company_id')
        parent_id = self.request.data.get('parent_id') or self.request.data.get('parent')
        company = None
        if company_id:
            company = Company.objects.filter(id=company_id).first()
        parent = None
        if parent_id:
            parent = FeedComment.objects.filter(id=parent_id, post=post).first()
        comment = serializer.save(author=self.request.user, post=post, company=company, parent=parent)

        comment_preview = (comment.text or "").strip()[:60]
        is_reply = bool(parent)
        title = f"{'Replied to comment on' if is_reply else 'Commented on'} post #{post.id}: \"{comment_preview}\""

        log_user_activity(
            request=self.request,
            user=self.request.user,
            action_type="COMMENT_CREATE",
            action_title=title,
            details={
                "comment_id": comment.id,
                "post_id": post.id,
                "post_author_email": post.author.email,
                "is_reply": is_reply,
                "parent_id": parent.id if parent else None,
                "comment_text": comment.text,
                "is_company": bool(company),
                "company_id": company.id if company else None,
                "company_name": company.name if company else None,
            }
        )

    def perform_update(self, serializer):
        instance = serializer.instance
        if instance.author != self.request.user and not self.request.user.is_staff:
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied("You can only edit your own comments.")
        comment = serializer.save()
        comment_preview = (comment.text or "").strip()[:60]
        log_user_activity(
            request=self.request,
            user=self.request.user,
            action_type="COMMENT_UPDATE",
            action_title=f"Updated comment #{comment.id} on post #{comment.post_id}: \"{comment_preview}\"",
            details={
                "comment_id": comment.id,
                "post_id": comment.post_id,
                "updated_text": comment.text,
            }
        )

    def perform_destroy(self, instance):
        if instance.author != self.request.user and not self.request.user.is_staff:
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied("You can only delete your own comments.")
        comment_id = instance.id
        post_id = instance.post_id
        text_snippet = (instance.text or "")[:60]
        is_admin = bool(self.request.user.is_staff and self.request.user != instance.author)
        instance.delete()
        log_user_activity(
            request=self.request,
            user=self.request.user,
            action_type="COMMENT_DELETE",
            action_title=f"Deleted comment #{comment_id} from post #{post_id}: \"{text_snippet}\"" + (" [Admin Action]" if is_admin else ""),
            details={
                "comment_id": comment_id,
                "post_id": post_id,
                "deleted_by": self.request.user.email,
                "is_admin_action": is_admin
            }
        )

    @action(detail=True, methods=['post'], permission_classes=[permissions.IsAuthenticated])
    def toggle_like(self, request, post_pk=None, pk=None):
        comment = self.get_object()
        user = request.user
        if comment.likes.filter(id=user.id).exists():
            comment.likes.remove(user)
            liked = False
            action_type = "COMMENT_UNLIKE"
            action_title = f"Unliked comment #{comment.id} on post #{comment.post_id}"
        else:
            comment.likes.add(user)
            liked = True
            action_type = "COMMENT_LIKE"
            action_title = f"Liked comment #{comment.id} on post #{comment.post_id}"

        log_user_activity(
            request=request,
            user=user,
            action_type=action_type,
            action_title=action_title,
            details={
                "comment_id": comment.id,
                "post_id": comment.post_id,
                "comment_author_email": comment.author.email,
                "comment_snippet": (comment.text or "")[:60],
                "liked": liked,
                "total_likes": comment.likes.count()
            }
        )
        return Response({
            'status': 'success',
            'has_liked': liked,
            'liked': liked,
            'likes_count': comment.likes.count()
        })


# ────────────────────────────────────────────────────────────────
# Connection ViewSet  (person ↔ person, requires mutual acceptance)
# ────────────────────────────────────────────────────────────────
class ConnectionViewSet(viewsets.ModelViewSet):
    serializer_class   = ConnectionSerializer
    permission_classes = [permissions.IsAuthenticated]
    http_method_names  = ['get', 'post', 'delete', 'patch', 'head', 'options']

    def get_queryset(self):
        user = self.request.user
        return Connection.objects.filter(
            Q(sender=user) | Q(receiver=user)
        ).exclude(status='withdrawn').select_related('sender', 'receiver')

    def create(self, request, *args, **kwargs):
        data = request.data.copy()
        raw_receiver = data.get('receiver')
        receiver = None
        if raw_receiver is not None:
            if str(raw_receiver).isdigit():
                receiver = User.objects.filter(id=int(raw_receiver)).first()
            if not receiver:
                profile = Profile.objects.filter(public_id=raw_receiver).first()
                if profile:
                    receiver = profile.user

        if not receiver:
            return Response({'detail': 'Receiver user not found.'}, status=status.HTTP_400_BAD_REQUEST)
        if receiver == request.user:
            return Response({'detail': 'You cannot connect with yourself.'}, status=status.HTTP_400_BAD_REQUEST)

        # Check existing connection
        existing = Connection.objects.filter(
            Q(sender=request.user, receiver=receiver) |
            Q(sender=receiver, receiver=request.user)
        ).exclude(status='withdrawn').first()
        if existing:
            # Return existing connection so frontend updates state seamlessly
            serializer = self.get_serializer(existing)
            return Response(serializer.data, status=status.HTTP_200_OK)

        data['receiver'] = receiver.id
        serializer = self.get_serializer(data=data)
        serializer.is_valid(raise_exception=True)
        conn = serializer.save(sender=request.user, receiver=receiver)

        try:
            Notification.objects.create(
                recipient=receiver,
                sender=request.user,
                message=f"{request.user.get_full_name() or request.user.email} sent you a connection request.",
                target_url="/connections"
            )
        except Exception:
            pass

        headers = self.get_success_headers(serializer.data)
        return Response(serializer.data, status=status.HTTP_201_CREATED, headers=headers)

    @action(detail=True, methods=['patch'])
    def accept(self, request, pk=None):
        conn = self.get_object()
        if conn.receiver != request.user:
            return Response({'detail': 'Only the receiver can accept.'}, status=status.HTTP_403_FORBIDDEN)
        if conn.status != 'pending':
            return Response({'detail': 'Request is not pending.'}, status=status.HTTP_400_BAD_REQUEST)
        conn.status = 'accepted'
        conn.save()
        try:
            Notification.objects.create(
                recipient=conn.sender,
                sender=request.user,
                message=f"{request.user.get_full_name() or request.user.email} accepted your connection request.",
                target_url="/connections"
            )
        except Exception:
            pass
        return Response(ConnectionSerializer(conn, context={'request': request}).data)

    @action(detail=True, methods=['patch'])
    def reject(self, request, pk=None):
        conn = self.get_object()
        if conn.receiver != request.user:
            return Response({'detail': 'Only the receiver can reject.'}, status=status.HTTP_403_FORBIDDEN)
        conn.status = 'rejected'
        conn.save()
        return Response({'status': 'rejected'})

    @action(detail=False, methods=['get'])
    def pending(self, request):
        """Requests sent TO me that are still pending."""
        qs = Connection.objects.filter(receiver=request.user, status='pending').select_related('sender', 'receiver')
        return Response(ConnectionSerializer(qs, many=True, context={'request': request}).data)

    @action(detail=False, methods=['get'])
    def status_with(self, request):
        """Check connection status with a specific user. ?user_id=<id or public_id>"""
        other_id = request.query_params.get('user_id')
        if not other_id:
            return Response({'detail': 'user_id is required.'}, status=status.HTTP_400_BAD_REQUEST)

        target_user = None
        if str(other_id).isdigit():
            target_user = User.objects.filter(id=int(other_id)).first()
        if not target_user:
            profile = Profile.objects.filter(public_id=other_id).first()
            if profile:
                target_user = profile.user
        if not target_user:
            return Response({'status': 'none'})

        if target_user == request.user:
            return Response({'status': 'self'})

        conn = Connection.objects.filter(
            Q(sender=request.user, receiver=target_user) |
            Q(receiver=request.user, sender=target_user)
        ).exclude(status='withdrawn').first()
        if not conn:
            return Response({'status': 'none'})
        data = ConnectionSerializer(conn, context={'request': request}).data
        data['i_am_sender'] = (conn.sender == request.user)
        return Response(data)

    @action(detail=False, methods=['get'])
    def suggestions(self, request):
        """
        Suggest members to connect with (Discover):
        ALWAYS strictly excludes:
          - Self
          - Already connected members (status='accepted')
          - Members with pending requests (sent or received)
        """
        user = request.user
        q = request.query_params.get('q', '').strip()

        # Find all user IDs connected or pending with the current user
        conns = Connection.objects.filter(
            Q(sender=user) | Q(receiver=user)
        ).exclude(status__in=['withdrawn', 'rejected']).values_list('sender_id', 'receiver_id')

        exclude_ids = {user.id}
        for s_id, r_id in conns:
            exclude_ids.add(s_id)
            exclude_ids.add(r_id)

        qs = User.objects.filter(is_active=True).exclude(id__in=exclude_ids)
        if q:
            qs = qs.filter(
                Q(first_name__icontains=q) |
                Q(last_name__icontains=q) |
                Q(email__icontains=q) |
                Q(profile__headline__icontains=q) |
                Q(profile__location__icontains=q)
            )

        limit_param = request.query_params.get('limit', '30')
        try:
            limit = int(limit_param)
        except ValueError:
            limit = 30

        users = qs.select_related('profile').order_by('-date_joined')[:limit]

        data = []
        for u in users:
            avatar = None
            headline = ""
            location = ""
            skills = []
            public_id = str(u.id)
            is_freelancer = False

            if hasattr(u, 'profile') and u.profile:
                prof = u.profile
                if prof.public_id:
                    public_id = str(prof.public_id)
                headline = prof.headline or ""
                location = prof.location or ""
                skills = prof.skills or []
                is_freelancer = prof.is_freelancer
                if prof.profile_picture:
                    try:
                        avatar = request.build_absolute_uri(prof.profile_picture.url)
                    except Exception:
                        avatar = prof.profile_picture.url

            name = u.get_full_name().strip() or u.email.split('@')[0]
            data.append({
                'id': u.id,
                'public_id': public_id,
                'name': name,
                'email': u.email,
                'avatar': avatar,
                'headline': headline,
                'location': location,
                'skills': skills[:4] if isinstance(skills, list) else [],
                'is_freelancer': is_freelancer,
                'connection_status': 'none',
                'connection_id': None,
                'i_am_sender': False,
            })
        return Response(data)

    def perform_destroy(self, instance):
        """Sender can withdraw; either party can disconnect accepted connections."""
        user = self.request.user
        if instance.sender != user and instance.receiver != user:
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied('Not your connection.')
        if instance.status == 'accepted':
            instance.delete()
        else:
            instance.status = 'withdrawn'
            instance.save()


# ────────────────────────────────────────────────────────────────
# CompanyFollow ViewSet  (person → company, no approval needed)
# ────────────────────────────────────────────────────────────────
class CompanyFollowViewSet(viewsets.ModelViewSet):
    serializer_class   = CompanyFollowSerializer
    permission_classes = [permissions.IsAuthenticated]
    http_method_names  = ['get', 'post', 'delete', 'head', 'options']

    def get_queryset(self):
        return CompanyFollow.objects.filter(follower=self.request.user).select_related('company')

    def create(self, request, *args, **kwargs):
        data = request.data.copy()
        raw_company = data.get('company')
        if raw_company is not None and not str(raw_company).isdigit():
            company = Company.objects.filter(public_id=raw_company).first()
            if company:
                data['company'] = company.id
        serializer = self.get_serializer(data=data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        headers = self.get_success_headers(serializer.data)
        return Response(serializer.data, status=status.HTTP_201_CREATED, headers=headers)

    def perform_create(self, serializer):
        company_id = self.request.data.get('company')
        company = None
        if company_id is not None:
            if str(company_id).isdigit():
                company = Company.objects.filter(id=int(company_id)).first()
            if not company:
                company = Company.objects.filter(public_id=company_id).first()
        if not company:
            from rest_framework.exceptions import ValidationError
            raise ValidationError('Company not found.')
        if CompanyFollow.objects.filter(follower=self.request.user, company=company).exists():
            from rest_framework.exceptions import ValidationError
            raise ValidationError('Already following this company.')
        serializer.save(follower=self.request.user, company=company)

    @action(detail=False, methods=['get'])
    def status_with(self, request):
        """Check if I follow a company. ?company_id=<id or public_id>"""
        company_id = request.query_params.get('company_id')
        if not company_id:
            return Response({'detail': 'company_id is required.'}, status=status.HTTP_400_BAD_REQUEST)
        company = None
        if str(company_id).isdigit():
            company = Company.objects.filter(id=int(company_id)).first()
        if not company:
            company = Company.objects.filter(public_id=company_id).first()
        if not company:
            return Response({'following': False})
        follow = CompanyFollow.objects.filter(follower=request.user, company=company).first()
        if follow:
            return Response({'following': True, 'follow_id': follow.id})
        return Response({'following': False})

    @action(detail=False, methods=['get'])
    def suggestions(self, request):
        """
        Suggest companies to follow, or search companies across the platform:
        - Support search query ?q= (matches name, industry, tagline, location)
        - Support limit ?limit= (default 20)
        """
        user = request.user
        follows = CompanyFollow.objects.filter(
            follower=user
        ).values('company_id', 'id')
        follow_map = {f['company_id']: f['id'] for f in follows}

        qs = Company.objects.filter(is_active=True).exclude(id__in=follow_map.keys())

        q = request.query_params.get('q', '').strip()
        if q:
            qs = qs.filter(
                Q(name__icontains=q) |
                Q(industry__icontains=q) |
                Q(tagline__icontains=q) |
                Q(location__icontains=q)
            )

        limit_param = request.query_params.get('limit', '20')
        try:
            limit = int(limit_param)
        except ValueError:
            limit = 20

        companies = qs.order_by('-id')[:limit]

        data = []
        for c in companies:
            logo_url = None
            if c.logo:
                try:
                    logo_url = request.build_absolute_uri(c.logo.url)
                except Exception:
                    logo_url = c.logo.url

            is_following = c.id in follow_map
            data.append({
                'id': c.id,
                'public_id': str(c.public_id),
                'company_id': c.company_id,
                'name': c.name,
                'tagline': c.tagline or "",
                'logo_url': logo_url,
                'industry': c.industry or "",
                'company_size': c.company_size or "",
                'location': c.location or "",
                'website': c.website or "",
                'is_following': is_following,
                'follow_id': follow_map.get(c.id),
            })
        return Response(data)

    @action(detail=False, methods=['get'])
    def followers_of(self, request):
        """List followers of a company. ?company_id=<id>"""
        company_id = request.query_params.get('company_id')
        if not company_id:
            return Response({'detail': 'company_id is required.'}, status=status.HTTP_400_BAD_REQUEST)
        qs = CompanyFollow.objects.filter(company_id=company_id).select_related('follower', 'company')
        return Response(CompanyFollowSerializer(qs, many=True, context={'request': request}).data)
