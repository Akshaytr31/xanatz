from rest_framework import serializers
from django.contrib.auth import get_user_model
from django.db import models
from django.core.mail import send_mail
from django.conf import settings
import random
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from .models import PrivacyPolicy, Profile, Experience, Education, Company, CompanyMember, OTP, JobOpening, JobApplication, RFP, RFPInterest, JobPostPlan, CompanySubscription, Notification, Message, PortfolioProject, CompanyReview, FreelancerReview, CompanyFAQ, CompanyMedia, UserActivityLog, FeedPost, FeedPostMedia, FeedComment, Connection, CompanyFollow
from .utils import log_user_activity

User = get_user_model()


class EmailTokenObtainPairSerializer(TokenObtainPairSerializer):
    """Custom serializer that uses 'email' instead of 'username'."""
    username_field = User.USERNAME_FIELD  # resolves to 'email'

    def validate(self, attrs):
        data = super().validate(attrs)
        from django.contrib.auth.models import update_last_login
        update_last_login(None, self.user)
        request = self.context.get('request')
        if self.user:
            log_user_activity(
                request=request,
                user=self.user,
                action_type='LOGIN',
                action_title='User logged in with email & password',
                details={'login_method': 'password', 'email': self.user.email}
            )
        return data



class SendOTPSerializer(serializers.Serializer):
    email = serializers.EmailField()

    def create(self, validated_data):
        email = validated_data.get('email')
        otp_code = str(random.randint(100000, 999999))
        
        # Save OTP to database
        otp_instance = OTP.objects.create(email=email, otp=otp_code)
        
        # Send OTP via email
        try:
            send_mail(
                'Your Xanatz OTP Code',
                f'Your OTP code is {otp_code}. It will expire in 10 minutes.',
                settings.DEFAULT_FROM_EMAIL,
                [email],
                fail_silently=False,
            )
        except Exception as e:
            print(f"Error sending email: {e}")
            raise serializers.ValidationError({"error": f"Failed to send OTP email: {str(e)}"})

        return otp_instance

class VerifyOTPSerializer(serializers.Serializer):
    email = serializers.EmailField()
    otp = serializers.CharField(max_length=6)

    def validate(self, data):
        email = data.get('email')
        otp_code = data.get('otp')
        
        otp_instance = OTP.objects.filter(email=email, otp=otp_code, is_verified=False).order_by('-created_at').first()
        
        if not otp_instance or not otp_instance.is_valid():
            raise serializers.ValidationError("Invalid or expired OTP.")
        
        # Mark as verified
        otp_instance.is_verified = True
        otp_instance.save()
        
        return data

class RegisterUserSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True)
    confirm_password = serializers.CharField(write_only=True)

    class Meta:
        model = User
        fields = ['email', 'password', 'confirm_password', 'first_name', 'last_name', 'phone_number', 'accepted_privacy_policy']

    def validate_email(self, value):
        email = value.lower().strip()
        if User.objects.filter(email__iexact=email).exists():
            raise serializers.ValidationError("An account with this email address already exists.")
        return email

    def validate(self, data):
        if data['password'] != data['confirm_password']:
            raise serializers.ValidationError({"password": "Passwords do not match."})
        if not data.get('accepted_privacy_policy', False):
            raise serializers.ValidationError({"accepted_privacy_policy": "You must accept the privacy policy."})
        
        # Check if email is verified via OTP
        email = data.get('email')
        if User.objects.filter(email__iexact=email).exists():
            raise serializers.ValidationError({"email": "An account with this email address already exists."})

        otp_instance = OTP.objects.filter(email=email, is_verified=True).order_by('-created_at').first()
        if not otp_instance or not otp_instance.is_valid():
            raise serializers.ValidationError({"email": "Email verification expired or not found. Please verify your email first."})
            
        return data

    def create(self, validated_data):
        validated_data.pop('confirm_password')
        password = validated_data.pop('password')
        user = User(**validated_data)
        user.set_password(password)
        user.save()
        return user



class ExperienceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Experience
        fields = '__all__'
        extra_kwargs = {'profile': {'required': False}}

class EducationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Education
        fields = '__all__'
        extra_kwargs = {
            'profile': {'required': False},
            'school': {'required': True, 'allow_blank': False},
            'degree': {'required': True, 'allow_blank': False},
            'field_of_study': {'required': True, 'allow_blank': False},
            'start_date': {'required': True, 'allow_null': False},
            'end_date': {'required': True, 'allow_null': False},
        }

class PortfolioProjectSerializer(serializers.ModelSerializer):
    class Meta:
        model = PortfolioProject
        fields = '__all__'
        extra_kwargs = {'profile': {'required': False}}

    def validate_technologies(self, value):
        if isinstance(value, str):
            import json
            try:
                value = json.loads(value)
            except json.JSONDecodeError:
                value = [t.strip() for t in value.split(',') if t.strip()]
        return value

class ProfileSerializer(serializers.ModelSerializer):
    experiences = ExperienceSerializer(many=True, read_only=True)
    educations = EducationSerializer(many=True, read_only=True)
    projects = PortfolioProjectSerializer(many=True, read_only=True)
    
    class Meta:
        model = Profile
        fields = [
            'public_id', 'headline', 'about', 'location', 'profile_picture', 
            'cover_image', 'website', 'skills', 'experiences', 'educations',
            'is_freelancer', 'hourly_rate', 'freelancer_currency', 
            'freelancer_availability', 'projects'
        ]


class PrivacyPolicySerializer(serializers.ModelSerializer):
    class Meta:
        model = PrivacyPolicy
        fields = ['id', 'content', 'updated_at', 'created_at']
        read_only_fields = ['id', 'updated_at', 'created_at']

class UserSearchSerializer(serializers.ModelSerializer):
    profile_picture = serializers.SerializerMethodField()
    headline = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ['id', 'email', 'first_name', 'last_name', 'profile_picture', 'headline']

    def get_profile_picture(self, obj):
        request = self.context.get('request')
        if hasattr(obj, 'profile') and obj.profile.profile_picture:
            if request:
                return request.build_absolute_uri(obj.profile.profile_picture.url)
            return obj.profile.profile_picture.url
        return None

    def get_headline(self, obj):
        if hasattr(obj, 'profile'):
            return obj.profile.headline
        return None

class FreelancerReviewSerializer(serializers.ModelSerializer):
    reviewer_name = serializers.SerializerMethodField()
    reviewer_profile_picture = serializers.SerializerMethodField()
    is_flagged = serializers.SerializerMethodField()

    class Meta:
        model = FreelancerReview
        fields = [
            'id', 'review_id', 'reviewer', 'reviewer_name', 'reviewer_profile_picture',
            'freelancer', 'rfp_interest', 'rating', 'review_text', 'is_flagged', 'created_at'
        ]
        read_only_fields = ['reviewer', 'freelancer']

    def get_reviewer_name(self, obj):
        return f"{obj.reviewer.first_name} {obj.reviewer.last_name}".strip() or obj.reviewer.email

    def get_reviewer_profile_picture(self, obj):
        request = self.context.get('request')
        if hasattr(obj.reviewer, 'profile') and obj.reviewer.profile.profile_picture:
            if request:
                return request.build_absolute_uri(obj.reviewer.profile.profile_picture.url)
            return obj.reviewer.profile.profile_picture.url
        return None

    def get_is_flagged(self, obj):
        request = self.context.get('request')
        if request and request.user and request.user.is_authenticated:
            if request.user.is_staff or request.user.is_superuser:
                return obj.is_flagged
            return obj.flagged_by.filter(id=request.user.id).exists()
        return False


class UserSerializer(serializers.ModelSerializer):
    profile = ProfileSerializer(read_only=True)
    profile_completion_percentage = serializers.ReadOnlyField()
    companies = serializers.SerializerMethodField()
    reviews = serializers.SerializerMethodField()
    average_rating = serializers.SerializerMethodField()
    reviews_count = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            'id', 'email', 'first_name', 'last_name', 'phone_number', 'is_staff', 'is_superuser',
            'profile', 'profile_completion_percentage', 'companies',
            'reviews', 'average_rating', 'reviews_count'
        ]

    def get_companies(self, obj):
        from .models import CompanyMember
        user_companies = Company.objects.filter(
            models.Q(members=obj) | models.Q(creator=obj) | models.Q(company_members__user=obj)
        ).distinct()
        result = []
        for c in user_companies:
            is_owner = c.creator_id == obj.id
            access_role = 'super_admin' if is_owner else None
            if not is_owner:
                membership = CompanyMember.objects.filter(company=c, user=obj).first()
                access_role = membership.access_role if membership else 'user'
            logo_url = None
            if c.logo:
                request = self.context.get('request')
                if request:
                    logo_url = request.build_absolute_uri(c.logo.url)
                else:
                    logo_url = c.logo.url
            result.append({
                "id": c.id,
                "company_id": c.company_id,
                "public_id": str(c.public_id),
                "name": c.name,
                "logo_url": logo_url,
                "is_owner": is_owner,
                "access_role": access_role
            })
        return result

    def get_reviews(self, obj):
        reviews = obj.freelancer_reviews.all().order_by('-created_at')
        return FreelancerReviewSerializer(reviews, many=True, context=self.context).data

    def get_average_rating(self, obj):
        reviews = obj.freelancer_reviews.all()
        if reviews.exists():
            avg = sum(r.rating for r in reviews) / reviews.count()
            return round(avg, 1)
        return 0.0

    def get_reviews_count(self, obj):
        return obj.freelancer_reviews.count()


class CompanyReviewSerializer(serializers.ModelSerializer):
    reviewer_name = serializers.SerializerMethodField()
    reviewer_profile_picture = serializers.SerializerMethodField()
    company_details = serializers.SerializerMethodField()
    is_flagged = serializers.SerializerMethodField()

    class Meta:
        model = CompanyReview
        fields = [
            'id', 'review_id', 'reviewer', 'reviewer_name', 'reviewer_profile_picture',
            'company', 'company_name', 'company_details', 'rfp_interest', 'rating', 'review_text', 'is_flagged', 'created_at'
        ]
        read_only_fields = ['reviewer', 'company']

    def get_reviewer_name(self, obj):
        return f"{obj.reviewer.first_name} {obj.reviewer.last_name}".strip() or obj.reviewer.email

    def get_reviewer_profile_picture(self, obj):
        request = self.context.get('request')
        if hasattr(obj.reviewer, 'profile') and obj.reviewer.profile.profile_picture:
            if request:
                return request.build_absolute_uri(obj.reviewer.profile.profile_picture.url)
            return obj.reviewer.profile.profile_picture.url
        return None

    def get_company_details(self, obj):
        if obj.company:
            request = self.context.get('request')
            logo_url = None
            if obj.company.logo:
                if request:
                    logo_url = request.build_absolute_uri(obj.company.logo.url)
                else:
                    logo_url = obj.company.logo.url
            return {
                'id': obj.company.id,
                'company_id': obj.company.company_id,
                'public_id': str(obj.company.public_id),
                'name': obj.company.name,
                'logo_url': logo_url,
                'industry': obj.company.industry,
                'location': obj.company.location
            }
        return None

    def get_is_flagged(self, obj):
        request = self.context.get('request')
        if request and request.user and request.user.is_authenticated:
            if request.user.is_staff or request.user.is_superuser:
                return obj.is_flagged
            return obj.flagged_by.filter(id=request.user.id).exists()
        return False


class CompanyMediaSerializer(serializers.ModelSerializer):
    file_url = serializers.SerializerMethodField()

    class Meta:
        model = CompanyMedia
        fields = ['id', 'company', 'media_type', 'title', 'caption', 'file', 'file_url', 'media_url', 'created_at']
        read_only_fields = ['id', 'created_at']

    def get_file_url(self, obj):
        if obj.file:
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.file.url)
            return obj.file.url
        return None


class CompanyFAQSerializer(serializers.ModelSerializer):
    class Meta:
        model = CompanyFAQ
        fields = ['id', 'company', 'question', 'answer', 'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at']


class CompanySerializer(serializers.ModelSerializer):
    members = serializers.PrimaryKeyRelatedField(many=True, read_only=True)
    members_details = serializers.SerializerMethodField()
    creator = serializers.PrimaryKeyRelatedField(read_only=True)
    creator_name = serializers.SerializerMethodField()
    logo_url = serializers.SerializerMethodField()
    active_subscription = serializers.SerializerMethodField()
    user_permissions = serializers.SerializerMethodField()
    reviews = serializers.SerializerMethodField()
    average_rating = serializers.SerializerMethodField()
    reviews_count = serializers.SerializerMethodField()
    employee_reviews = serializers.SerializerMethodField()
    employee_average_rating = serializers.SerializerMethodField()
    employee_reviews_count = serializers.SerializerMethodField()
    partner_reviews = serializers.SerializerMethodField()
    partner_average_rating = serializers.SerializerMethodField()
    partner_reviews_count = serializers.SerializerMethodField()
    faqs = CompanyFAQSerializer(many=True, read_only=True)
    media_items = CompanyMediaSerializer(many=True, read_only=True)

    class Meta:
        model = Company
        fields = [
            'id', 'company_id', 'public_id', 'name', 'tagline', 'description', 'logo', 'logo_url',
            'website', 'industry', 'company_size', 'location', 'founded_year',
            'linkedin_url', 'twitter_url', 'rfp_response_days', 'is_active', 'is_recently_active', 'last_activity_date',
            'creator', 'creator_name', 'members', 'members_details',
            'active_subscription', 'user_permissions', 'created_at', 'updated_at',
            'reviews', 'average_rating', 'reviews_count',
            'employee_reviews', 'employee_average_rating', 'employee_reviews_count',
            'partner_reviews', 'partner_average_rating', 'partner_reviews_count',
            'faqs', 'media_items'
        ]

    def get_members_details(self, obj):
        request = self.context.get('request')
        details = []
        for company_member in obj.company_members.select_related('user', 'user__profile').all():
            member = company_member.user
            # Ensure every member has a profile (handles Google OAuth users created before signal)
            profile, _ = Profile.objects.get_or_create(user=member)
            profile_pic = None
            if profile.profile_picture:
                if request:
                    profile_pic = request.build_absolute_uri(profile.profile_picture.url)
                else:
                    profile_pic = profile.profile_picture.url
            details.append({
                'id': member.id,
                'first_name': member.first_name,
                'last_name': member.last_name,
                'email': member.email,
                'profile_picture': profile_pic,
                'public_id': str(profile.public_id),
                'headline': profile.headline,
                'access_role': company_member.access_role,
                'position': company_member.position
            })
        return details

    def get_creator_name(self, obj):
        if obj.creator:
            return f"{obj.creator.first_name} {obj.creator.last_name}".strip() or obj.creator.email
        return None

    def get_logo_url(self, obj):
        request = self.context.get('request')
        if obj.logo and request:
            return request.build_absolute_uri(obj.logo.url)
        return None

    def get_active_subscription(self, obj):
        sub = obj.subscriptions.filter(is_active=True).first()
        if sub:
            return {
                'id': sub.id,
                'plan_name': sub.plan.name,
                'plan_display_name': sub.plan.display_name,
                'max_jobs': sub.plan.max_jobs,
                'jobs_used': sub.jobs_used,
                'jobs_remaining': sub.jobs_remaining,
                'job_duration_days': sub.plan.job_duration_days,
                'activated_at': sub.activated_at,
                'is_credits_exhausted': sub.is_credits_exhausted,
            }
        return None

    def get_user_permissions(self, obj):
        request = self.context.get('request')
        if not request or not request.user or not request.user.is_authenticated:
            return {
                'role': None,
                'can_manage_roles': False,
                'can_assign_super_admin': False,
                'can_manage_profile': False,
                'can_manage_hr': False,
                'can_manage_accounting': False,
                'can_manage_rfp': False,
            }
        from .utils import (
            get_user_company_role,
            can_manage_company_roles,
            can_assign_super_admin,
            can_manage_company_profile,
            can_manage_company_hr,
            can_manage_company_accounting,
            can_manage_company_rfp
        )
        user = request.user
        return {
            'role': get_user_company_role(user, obj),
            'can_manage_roles': can_manage_company_roles(user, obj),
            'can_assign_super_admin': can_assign_super_admin(user, obj),
            'can_manage_profile': can_manage_company_profile(user, obj),
            'can_manage_hr': can_manage_company_hr(user, obj),
            'can_manage_accounting': can_manage_company_accounting(user, obj),
            'can_manage_rfp': can_manage_company_rfp(user, obj),
        }

    def get_reviews(self, obj):
        reviews = obj.reviews.all().order_by('-created_at')
        return CompanyReviewSerializer(reviews, many=True, context=self.context).data

    def get_average_rating(self, obj):
        reviews = obj.reviews.all()
        if reviews.exists():
            avg = sum(r.rating for r in reviews) / reviews.count()
            return round(avg, 1)
        return 0.0

    def get_reviews_count(self, obj):
        return obj.reviews.count()

    def get_employee_reviews(self, obj):
        reviews = obj.reviews.filter(rfp_interest__isnull=True).order_by('-created_at')
        return CompanyReviewSerializer(reviews, many=True, context=self.context).data

    def get_employee_average_rating(self, obj):
        reviews = obj.reviews.filter(rfp_interest__isnull=True)
        if reviews.exists():
            avg = sum(r.rating for r in reviews) / reviews.count()
            return round(avg, 1)
        return 0.0

    def get_employee_reviews_count(self, obj):
        return obj.reviews.filter(rfp_interest__isnull=True).count()

    def get_partner_reviews(self, obj):
        reviews = obj.reviews.filter(rfp_interest__isnull=False).order_by('-created_at')
        return CompanyReviewSerializer(reviews, many=True, context=self.context).data

    def get_partner_average_rating(self, obj):
        reviews = obj.reviews.filter(rfp_interest__isnull=False)
        if reviews.exists():
            avg = sum(r.rating for r in reviews) / reviews.count()
            return round(avg, 1)
        return 0.0

    def get_partner_reviews_count(self, obj):
        return obj.reviews.filter(rfp_interest__isnull=False).count()


class JobOpeningSerializer(serializers.ModelSerializer):
    company_name = serializers.ReadOnlyField(source='company.name')
    company_logo_url = serializers.SerializerMethodField()
    industry = serializers.ReadOnlyField(source='company.industry')
    is_expired = serializers.SerializerMethodField()
    is_flagged = serializers.SerializerMethodField()

    class Meta:
        model = JobOpening
        fields = [
            'id', 'job_id', 'version', 'company', 'company_name', 'company_logo_url', 'industry',
            'title', 'description', 'requirements', 'location',
            'job_type', 'salary_range', 'category', 'sub_category',
            'is_active', 'is_frozen', 'expires_at', 'is_expired', 'created_at', 'updated_at',
            'is_flagged', 'flag_reason'
        ]

    def get_company_logo_url(self, obj):
        request = self.context.get('request')
        if obj.company.logo and request:
            return request.build_absolute_uri(obj.company.logo.url)
        return None

    def get_is_expired(self, obj):
        return obj.is_expired

    def get_is_flagged(self, obj):
        request = self.context.get('request')
        if request and request.user and request.user.is_authenticated:
            if request.user.is_staff or request.user.is_superuser:
                return obj.is_flagged
            return obj.flagged_by.filter(id=request.user.id).exists()
        return False


class JobApplicationSerializer(serializers.ModelSerializer):
    job_title = serializers.ReadOnlyField(source='job_opening.title')
    company_name = serializers.ReadOnlyField(source='job_opening.company.name')
    applicant_email = serializers.ReadOnlyField(source='applicant.email')

    class Meta:
        model = JobApplication
        fields = [
            'id', 'job_opening', 'job_title', 'company_name', 'applicant', 'applicant_email',
            'full_name', 'email', 'phone_number', 'date_of_birth',
            'cover_letter', 'resume', 'portfolio_url', 'key_skills', 'status',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['applicant']
        extra_kwargs = {
            'phone_number': {'required': True, 'allow_blank': False, 'allow_null': False},
            'date_of_birth': {'required': True, 'allow_null': False},
            'resume': {'required': True, 'allow_null': False},
        }

    def validate_phone_number(self, value):
        import re
        cleaned = (value or '').strip()
        if not cleaned:
            raise serializers.ValidationError("Mobile number is required.")
        digits = re.sub(r'\D', '', cleaned)
        if len(digits) < 7 or len(digits) > 15:
            raise serializers.ValidationError("Please enter a valid mobile number (7 to 15 digits).")
        return cleaned

    def validate_date_of_birth(self, value):
        from datetime import date
        if not value:
            raise serializers.ValidationError("Date of birth is required.")
        if value >= date.today():
            raise serializers.ValidationError("Date of birth must be in the past.")
        return value

    def validate_resume(self, value):
        if not value:
            raise serializers.ValidationError("Resume / CV is required.")
        return value


class RFPSerializer(serializers.ModelSerializer):
    company_name = serializers.ReadOnlyField(source='company.name')
    company_logo_url = serializers.SerializerMethodField()
    is_flagged = serializers.SerializerMethodField()

    class Meta:
        model = RFP
        fields = [
            'id', 'rfp_id', 'company', 'company_name', 'company_logo_url',
            'title', 'description', 'requirements', 'budget',
            'deadline', 'category', 'sub_category', 'is_active', 'created_at', 'updated_at',
            'is_flagged', 'flag_reason', 'version'
        ]

    def get_company_logo_url(self, obj):
        request = self.context.get('request')
        if obj.company.logo and request:
            return request.build_absolute_uri(obj.company.logo.url)
        return None

    def get_is_flagged(self, obj):
        request = self.context.get('request')
        if request and request.user and request.user.is_authenticated:
            if request.user.is_staff or request.user.is_superuser:
                return obj.is_flagged
            return obj.flagged_by.filter(id=request.user.id).exists()
        return False


class RFPInterestSerializer(serializers.ModelSerializer):
    rfp_title = serializers.ReadOnlyField(source='rfp.title')
    rfp_company_name = serializers.ReadOnlyField(source='rfp.company.name')
    user_email = serializers.ReadOnlyField(source='user.email')
    applicant_company_name = serializers.ReadOnlyField(source='applicant_company.name', default=None)
    applicant_company_logo_url = serializers.SerializerMethodField()
    associated_review = serializers.SerializerMethodField()
    submitted_by_name = serializers.SerializerMethodField()
    submitted_by_email = serializers.ReadOnlyField(source='user.email')
    submitted_by_avatar = serializers.SerializerMethodField()

    class Meta:
        model = RFPInterest
        fields = [
            'id', 'quotation_id', 'rfp', 'rfp_title', 'rfp_company_name', 'user', 'user_email',
            'applicant_company', 'applicant_company_name', 'applicant_company_logo_url',
            'company_name', 'email', 'phone_number', 'proposal_summary',
            'attached_file', 'status', 'is_reviewed', 'associated_review', 'created_at',
            'submitted_by_name', 'submitted_by_email', 'submitted_by_avatar'
        ]
        read_only_fields = ['user', 'quotation_id']

    def get_submitted_by_name(self, obj):
        if obj.user:
            name = f"{obj.user.first_name} {obj.user.last_name}".strip()
            return name if name else obj.user.email.split('@')[0]
        return None

    def get_submitted_by_avatar(self, obj):
        request = self.context.get('request')
        if obj.user and hasattr(obj.user, 'profile') and obj.user.profile and obj.user.profile.profile_picture:
            try:
                if request:
                    return request.build_absolute_uri(obj.user.profile.profile_picture.url)
                return obj.user.profile.profile_picture.url
            except Exception:
                return None
        return None

    def get_applicant_company_logo_url(self, obj):
        request = self.context.get('request')
        if obj.applicant_company and obj.applicant_company.logo and request:
            return request.build_absolute_uri(obj.applicant_company.logo.url)
        return None

    def get_associated_review(self, obj):
        company_review = obj.company_reviews.first()
        if company_review:
            return {
                'id': company_review.id,
                'rating': company_review.rating,
                'review_text': company_review.review_text,
                'type': 'company'
            }
        freelancer_review = obj.freelancer_reviews.first()
        if freelancer_review:
            return {
                'id': freelancer_review.id,
                'rating': freelancer_review.rating,
                'review_text': freelancer_review.review_text,
                'type': 'freelancer'
            }
        return None


class JobPostPlanSerializer(serializers.ModelSerializer):
    class Meta:
        model = JobPostPlan
        fields = ['id', 'name', 'display_name', 'price', 'max_jobs', 'job_duration_days', 'description', 'features', 'is_active']


class CompanySubscriptionSerializer(serializers.ModelSerializer):
    plan_details = JobPostPlanSerializer(source='plan', read_only=True)
    jobs_remaining = serializers.ReadOnlyField()
    is_credits_exhausted = serializers.ReadOnlyField()

    class Meta:
        model = CompanySubscription
        fields = ['id', 'company', 'plan', 'plan_details', 'jobs_used', 'jobs_remaining', 'is_credits_exhausted', 'activated_at', 'is_active']
        read_only_fields = ['company', 'jobs_used', 'activated_at']


class NotificationSerializer(serializers.ModelSerializer):
    sender_email = serializers.ReadOnlyField(source='sender.email')
    sender_name = serializers.SerializerMethodField()
    sender_profile_picture = serializers.SerializerMethodField()

    class Meta:
        model = Notification
        fields = ['id', 'recipient', 'sender', 'sender_email', 'sender_name', 'sender_profile_picture', 'message', 'is_read', 'created_at', 'target_url']
        read_only_fields = ['id', 'recipient', 'sender', 'created_at']

    def get_sender_name(self, obj):
        if not obj.sender:
            return None
        name = f"{obj.sender.first_name or ''} {obj.sender.last_name or ''}".strip()
        return name or obj.sender.email

    def get_sender_profile_picture(self, obj):
        if not obj.sender:
            return None
        request = self.context.get('request')
        if hasattr(obj.sender, 'profile') and obj.sender.profile.profile_picture:
            if request:
                return request.build_absolute_uri(obj.sender.profile.profile_picture.url)
            return obj.sender.profile.profile_picture.url
        return None


class MessageSerializer(serializers.ModelSerializer):
    sender_email = serializers.ReadOnlyField(source='sender.email')
    recipient_email = serializers.ReadOnlyField(source='recipient.email', default=None)
    company_name = serializers.ReadOnlyField(source='company.name', default=None)
    sender_company_name = serializers.ReadOnlyField(source='sender_company.name', default=None)
    sender_company_logo = serializers.SerializerMethodField()
    rfp_title = serializers.ReadOnlyField(source='rfp.title', default=None)
    rfp_code = serializers.ReadOnlyField(source='rfp.rfp_id', default=None)
    sender_avatar = serializers.SerializerMethodField()
    sender_name = serializers.SerializerMethodField()
    recipient_name = serializers.SerializerMethodField()
    sender_role = serializers.SerializerMethodField()
    sender_position = serializers.SerializerMethodField()
    is_xanatz_admin = serializers.SerializerMethodField()

    class Meta:
        model = Message
        fields = [
            'id', 'sender', 'sender_email', 'sender_name', 'sender_avatar',
            'sender_company', 'sender_company_name', 'sender_company_logo',
            'sender_role', 'sender_position', 'is_xanatz_admin',
            'recipient', 'recipient_email', 'recipient_name',
            'company', 'company_name', 'rfp', 'rfp_title', 'rfp_code',
            'content', 'is_read', 'created_at'
        ]
        read_only_fields = ['id', 'sender', 'sender_company', 'rfp', 'created_at']

    def get_sender_company_logo(self, obj):
        if obj.sender_company and obj.sender_company.logo:
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.sender_company.logo.url)
            return obj.sender_company.logo.url
        return None

    def get_sender_avatar(self, obj):
        if obj.sender and hasattr(obj.sender, 'profile') and obj.sender.profile.profile_picture:
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.sender.profile.profile_picture.url)
            return obj.sender.profile.profile_picture.url
        return None

    def get_is_xanatz_admin(self, obj):
        if not obj.sender:
            return False
        if obj.sender.is_staff or obj.sender.is_superuser:
            return True
        if obj.sender.email and ('xanatz' in obj.sender.email.lower() or 'admin' in obj.sender.email.lower()):
            return True
        # Non-member-of-target-company fallback only applies to non-RFP admin moderation channels
        if not obj.rfp_id and obj.company and not CompanyMember.objects.filter(company=obj.company, user=obj.sender).exists() and obj.company.creator_id != obj.sender.id:
            return True
        return False

    def get_sender_name(self, obj):
        if not obj.sender:
            return "System"
        if self.get_is_xanatz_admin(obj):
            name = f"{obj.sender.first_name or ''} {obj.sender.last_name or ''}".strip()
            return f"Xanatz Admin ({name})" if name else "Xanatz Admin"
        user_name = f"{obj.sender.first_name or ''} {obj.sender.last_name or ''}".strip() or obj.sender.email
        if obj.sender_company:
            return f"{obj.sender_company.name} ({user_name})"
        return user_name

    def get_recipient_name(self, obj):
        if not obj.recipient:
            return obj.company.name if obj.company else "Company"
        name = f"{obj.recipient.first_name or ''} {obj.recipient.last_name or ''}".strip()
        return name or obj.recipient.email

    def get_sender_role(self, obj):
        if not obj.sender:
            return None
        if self.get_is_xanatz_admin(obj):
            return "Xanatz Admin"
        if obj.sender_company:
            if obj.sender_company.creator_id == obj.sender.id:
                return f"{obj.sender_company.name} Owner"
            member = CompanyMember.objects.filter(company=obj.sender_company, user=obj.sender).first()
            if member:
                role_map = {
                    'super_admin': 'Super Admin',
                    'admin': 'Admin',
                    'hr': 'HR Manager',
                    'accountant': 'Accountant',
                    'user': 'Team Member',
                }
                return f"{obj.sender_company.name} {role_map.get(member.access_role, 'Member')}"
            return f"{obj.sender_company.name} Member"

        # In an RFP chat, if sender_company is not set, the user is messaging from their Personal Profile
        if obj.rfp_id:
            return "Personal Profile"

        if obj.company:
            if obj.company.creator_id == obj.sender.id:
                return "Company Owner"
            member = CompanyMember.objects.filter(company=obj.company, user=obj.sender).first()
            if member:
                role_map = {
                    'super_admin': 'Company Super Admin',
                    'admin': 'Company Admin',
                    'hr': 'Company HR Manager',
                    'accountant': 'Company Accountant',
                    'user': 'Company Member',
                }
                return role_map.get(member.access_role, 'Company Member')
        member = CompanyMember.objects.filter(user=obj.sender).first()
        if member:
            role_map = {
                'super_admin': 'Company Super Admin',
                'admin': 'Company Admin',
                'hr': 'Company HR Manager',
                'accountant': 'Company Accountant',
                'user': 'Company Member',
            }
            return role_map.get(member.access_role, 'Company Member')
        return "General User"

    def get_sender_position(self, obj):
        if not obj.sender:
            return None
        if self.get_is_xanatz_admin(obj):
            return None
        if obj.rfp_id and not obj.sender_company_id:
            return None
        if obj.sender_company:
            member = CompanyMember.objects.filter(company=obj.sender_company, user=obj.sender).first()
            if member and member.position:
                return member.position
        if obj.company:
            member = CompanyMember.objects.filter(company=obj.company, user=obj.sender).first()
            if member and member.position:
                return member.position
        member = CompanyMember.objects.filter(user=obj.sender).first()
        if member and member.position:
            return member.position
        return None


class PublicCompanySerializer(serializers.ModelSerializer):
    members_details = serializers.SerializerMethodField()
    logo_url = serializers.SerializerMethodField()
    jobs = serializers.SerializerMethodField()
    rfps = serializers.SerializerMethodField()
    reviews = serializers.SerializerMethodField()
    average_rating = serializers.SerializerMethodField()
    reviews_count = serializers.SerializerMethodField()
    employee_reviews = serializers.SerializerMethodField()
    employee_average_rating = serializers.SerializerMethodField()
    employee_reviews_count = serializers.SerializerMethodField()
    partner_reviews = serializers.SerializerMethodField()
    partner_average_rating = serializers.SerializerMethodField()
    partner_reviews_count = serializers.SerializerMethodField()
    faqs = CompanyFAQSerializer(many=True, read_only=True)
    media_items = CompanyMediaSerializer(many=True, read_only=True)

    class Meta:
        model = Company
        fields = [
            'id', 'public_id', 'name', 'tagline', 'description', 'logo_url',
            'website', 'industry', 'company_size', 'location', 'founded_year',
            'linkedin_url', 'twitter_url', 'is_recently_active', 'last_activity_date', 'members_details', 'jobs', 'rfps',
            'reviews', 'average_rating', 'reviews_count',
            'employee_reviews', 'employee_average_rating', 'employee_reviews_count',
            'partner_reviews', 'partner_average_rating', 'partner_reviews_count',
            'faqs', 'media_items'
        ]

    def get_members_details(self, obj):
        request = self.context.get('request')
        details = []
        for company_member in obj.company_members.select_related('user', 'user__profile').all():
            member = company_member.user
            profile, _ = Profile.objects.get_or_create(user=member)
            profile_pic = None
            if profile.profile_picture:
                if request:
                    profile_pic = request.build_absolute_uri(profile.profile_picture.url)
                else:
                    profile_pic = profile.profile_picture.url
            details.append({
                'id': member.id,
                'first_name': member.first_name,
                'last_name': member.last_name,
                'email': member.email,
                'profile_picture': profile_pic,
                'public_id': str(profile.public_id),
                'headline': profile.headline,
                'position': company_member.position
            })
        return details

    def get_logo_url(self, obj):
        request = self.context.get('request')
        if obj.logo:
            if request:
                return request.build_absolute_uri(obj.logo.url)
            return obj.logo.url
        return None

    def get_jobs(self, obj):
        from django.utils import timezone
        jobs = obj.job_openings.filter(is_active=True, is_flagged=False).filter(
            models.Q(expires_at__isnull=True) | models.Q(expires_at__gt=timezone.now())
        ).order_by('-created_at')
        return JobOpeningSerializer(jobs, many=True, context=self.context).data

    def get_rfps(self, obj):
        rfps = obj.rfps.filter(is_active=True, is_flagged=False)
        return RFPSerializer(rfps, many=True, context=self.context).data

    def get_reviews(self, obj):
        reviews = obj.reviews.all().order_by('-created_at')
        return CompanyReviewSerializer(reviews, many=True, context=self.context).data

    def get_average_rating(self, obj):
        reviews = obj.reviews.all()
        if reviews.exists():
            avg = sum(r.rating for r in reviews) / reviews.count()
            return round(avg, 1)
        return 0.0

    def get_reviews_count(self, obj):
        return obj.reviews.count()

    def get_employee_reviews(self, obj):
        reviews = obj.reviews.filter(rfp_interest__isnull=True).order_by('-created_at')
        return CompanyReviewSerializer(reviews, many=True, context=self.context).data

    def get_employee_average_rating(self, obj):
        reviews = obj.reviews.filter(rfp_interest__isnull=True)
        if reviews.exists():
            avg = sum(r.rating for r in reviews) / reviews.count()
            return round(avg, 1)
        return 0.0

    def get_employee_reviews_count(self, obj):
        return obj.reviews.filter(rfp_interest__isnull=True).count()

    def get_partner_reviews(self, obj):
        reviews = obj.reviews.filter(rfp_interest__isnull=False).order_by('-created_at')
        return CompanyReviewSerializer(reviews, many=True, context=self.context).data

    def get_partner_average_rating(self, obj):
        reviews = obj.reviews.filter(rfp_interest__isnull=False)
        if reviews.exists():
            avg = sum(r.rating for r in reviews) / reviews.count()
            return round(avg, 1)
        return 0.0

    def get_partner_reviews_count(self, obj):
        return obj.reviews.filter(rfp_interest__isnull=False).count()


class UserActivityLogSerializer(serializers.ModelSerializer):
    user_id = serializers.IntegerField(source='user.id', read_only=True)
    user_profile_picture = serializers.SerializerMethodField()
    user_public_id = serializers.SerializerMethodField()

    class Meta:
        model = UserActivityLog
        fields = [
            'id', 'user_id', 'user_email', 'user_name',
            'user_profile_picture', 'user_public_id',
            'action_type', 'action_title', 'details',
            'ip_address', 'user_agent', 'created_at'
        ]

    def get_user_profile_picture(self, obj):
        request = self.context.get('request')
        if obj.user and hasattr(obj.user, 'profile') and obj.user.profile.profile_picture:
            url = obj.user.profile.profile_picture.url
            return request.build_absolute_uri(url) if request else url
        return None

    def get_user_public_id(self, obj):
        if obj.user and hasattr(obj.user, 'profile') and obj.user.profile.public_id:
            return str(obj.user.profile.public_id)
        return str(obj.user_id) if obj.user_id else None



class FeedCommentSerializer(serializers.ModelSerializer):
    author_name = serializers.SerializerMethodField()
    author_email = serializers.CharField(source='author.email', read_only=True)
    author_profile_picture = serializers.SerializerMethodField()
    author_id = serializers.IntegerField(source='author.id', read_only=True)
    company_name = serializers.CharField(source='company.name', read_only=True, default=None)
    company_id = serializers.IntegerField(source='company.id', read_only=True, default=None)
    author_public_id = serializers.SerializerMethodField()
    company_public_id = serializers.SerializerMethodField()
    is_company = serializers.SerializerMethodField()
    parent_id = serializers.IntegerField(source='parent.id', read_only=True, default=None)
    reply_to_name = serializers.SerializerMethodField()
    replies_count = serializers.SerializerMethodField()
    likes_count = serializers.SerializerMethodField()
    has_liked = serializers.SerializerMethodField()

    class Meta:
        model = FeedComment
        fields = [
            'id', 'post', 'parent_id', 'author_id', 'author_name', 'author_email', 'author_profile_picture',
            'author_public_id', 'company_id', 'company_name', 'company_public_id', 'is_company',
            'reply_to_name', 'replies_count', 'likes_count', 'has_liked', 'text', 'created_at', 'updated_at'
        ]
        read_only_fields = ['post', 'parent_id', 'author_id', 'author_name', 'author_email', 'author_profile_picture',
                             'author_public_id', 'company_id', 'company_name', 'company_public_id',
                             'is_company', 'reply_to_name', 'replies_count', 'likes_count', 'has_liked',
                             'created_at', 'updated_at']

    def get_likes_count(self, obj):
        return obj.likes.count()

    def get_has_liked(self, obj):
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            return obj.likes.filter(id=request.user.id).exists()
        return False

    def get_reply_to_name(self, obj):
        if not obj.parent:
            return None
        if obj.parent.company:
            return obj.parent.company.name
        name = obj.parent.author.get_full_name().strip()
        return name if name else obj.parent.author.email

    def get_replies_count(self, obj):
        return obj.replies.count()

    def get_author_name(self, obj):
        if obj.company:
            return obj.company.name
        name = obj.author.get_full_name().strip()
        return name if name else obj.author.email

    def get_author_public_id(self, obj):
        if hasattr(obj.author, 'profile') and obj.author.profile.public_id:
            return str(obj.author.profile.public_id)
        return str(obj.author_id)

    def get_company_public_id(self, obj):
        if obj.company and obj.company.public_id:
            return str(obj.company.public_id)
        if obj.company_id:
            return str(obj.company_id)
        return None

    def get_author_profile_picture(self, obj):
        request = self.context.get('request')
        if obj.company and obj.company.logo:
            url = obj.company.logo.url
            return request.build_absolute_uri(url) if request else url
        if hasattr(obj.author, 'profile') and obj.author.profile.profile_picture:
            url = obj.author.profile.profile_picture.url
            return request.build_absolute_uri(url) if request else url
        return None

    def get_is_company(self, obj):
        return obj.company is not None


class FeedPostMediaSerializer(serializers.ModelSerializer):
    file = serializers.SerializerMethodField()

    class Meta:
        model = FeedPostMedia
        fields = ['id', 'file', 'order', 'created_at']

    def get_file(self, obj):
        request = self.context.get('request')
        if obj.file:
            url = obj.file.url
            return request.build_absolute_uri(url) if request else url
        return None


class FeedPostSerializer(serializers.ModelSerializer):
    author_name = serializers.CharField(source='author.get_full_name', read_only=True)
    author_email = serializers.CharField(source='author.email', read_only=True)
    author_public_id = serializers.SerializerMethodField()
    author_profile_picture = serializers.SerializerMethodField()
    company_name = serializers.CharField(source='company.name', read_only=True)
    company_public_id = serializers.SerializerMethodField()
    company_logo = serializers.SerializerMethodField()
    likes_count = serializers.SerializerMethodField()
    has_liked = serializers.SerializerMethodField()
    comments_count = serializers.SerializerMethodField()
    media_files = serializers.SerializerMethodField()

    class Meta:
        model = FeedPost
        fields = [
            'id', 'author', 'author_name', 'author_email', 'author_public_id', 'author_profile_picture',
            'company', 'company_name', 'company_public_id', 'company_logo', 'content', 'media', 'media_files',
            'likes_count', 'has_liked', 'comments_count', 'created_at', 'updated_at'
        ]
        read_only_fields = ['author', 'company']

    def get_media_files(self, obj):
        request = self.context.get('request')
        items = []
        medias = obj.media_files.all()
        if medias.exists():
            for m in medias:
                url = m.file.url if m.file else None
                if url and request:
                    url = request.build_absolute_uri(url)
                if url:
                    items.append({
                        'id': m.id,
                        'file': url,
                        'order': m.order,
                    })
        elif obj.media:
            url = obj.media.url
            if request:
                url = request.build_absolute_uri(url)
            items.append({
                'id': 0,
                'file': url,
                'order': 0,
            })
        return items

    def get_author_public_id(self, obj):
        if hasattr(obj.author, 'profile') and obj.author.profile.public_id:
            return str(obj.author.profile.public_id)
        return str(obj.author.id)

    def get_company_public_id(self, obj):
        if obj.company and obj.company.public_id:
            return str(obj.company.public_id)
        if obj.company:
            return str(obj.company.id)
        return None

    def get_author_profile_picture(self, obj):
        request = self.context.get('request')
        if hasattr(obj.author, 'profile') and obj.author.profile.profile_picture:
            url = obj.author.profile.profile_picture.url
            if request:
                return request.build_absolute_uri(url)
            return url
        return None

    def get_company_logo(self, obj):
        request = self.context.get('request')
        if obj.company and obj.company.logo:
            url = obj.company.logo.url
            if request:
                return request.build_absolute_uri(url)
            return url
        return None

    def get_likes_count(self, obj):
        return obj.likes.count() + obj.company_likes.count()

    def get_has_liked(self, obj):
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            company_id = request.query_params.get('company_id')
            if company_id:
                return obj.company_likes.filter(id=company_id).exists()
            return obj.likes.filter(id=request.user.id).exists()
        return False

    def get_comments_count(self, obj):
        return obj.comments.count()


class ConnectionSerializer(serializers.ModelSerializer):
    sender_id     = serializers.IntegerField(source='sender.id',   read_only=True)
    sender_name   = serializers.SerializerMethodField()
    sender_avatar = serializers.SerializerMethodField()
    receiver_id   = serializers.IntegerField(source='receiver.id', read_only=True)
    receiver_name = serializers.SerializerMethodField()
    receiver_avatar = serializers.SerializerMethodField()

    class Meta:
        model  = Connection
        fields = [
            'id', 'sender_id', 'sender_name', 'sender_avatar',
            'receiver_id', 'receiver_name', 'receiver_avatar',
            'status', 'created_at', 'updated_at',
        ]
        read_only_fields = [
            'sender_id', 'sender_name', 'sender_avatar',
            'receiver_id', 'receiver_name', 'receiver_avatar',
            'status', 'created_at', 'updated_at',
        ]

    def _get_avatar(self, user, request):
        try:
            if user.profile and user.profile.profile_picture:
                url = user.profile.profile_picture.url
                return request.build_absolute_uri(url) if request else url
        except Exception:
            pass
        return None

    def get_sender_name(self, obj):
        name = obj.sender.get_full_name().strip()
        return name if name else obj.sender.email

    def get_receiver_name(self, obj):
        name = obj.receiver.get_full_name().strip()
        return name if name else obj.receiver.email

    def get_sender_avatar(self, obj):
        request = self.context.get('request')
        return self._get_avatar(obj.sender, request)

    def get_receiver_avatar(self, obj):
        request = self.context.get('request')
        return self._get_avatar(obj.receiver, request)


class CompanyFollowSerializer(serializers.ModelSerializer):
    company_name = serializers.CharField(source='company.name',     read_only=True)
    company_logo = serializers.SerializerMethodField()
    follower_id  = serializers.IntegerField(source='follower.id',   read_only=True)

    class Meta:
        model  = CompanyFollow
        fields = ['id', 'follower_id', 'company', 'company_name', 'company_logo', 'created_at']
        read_only_fields = ['follower_id', 'company_name', 'company_logo', 'created_at']

    def get_company_logo(self, obj):
        request = self.context.get('request')
        try:
            if obj.company.logo:
                url = obj.company.logo.url
                return request.build_absolute_uri(url) if request else url
        except Exception:
            pass
        return None
