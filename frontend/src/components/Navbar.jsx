import React, { useState, useEffect, useRef } from "react";
import { Image, Button } from "@chakra-ui/react";
import {
  Search,
  Activity,
  Home,
  Users,
  Briefcase,
  MessageSquare,
  Bell,
  User,
  LogOut,
  LayoutDashboard,
  Settings,
  HelpCircle,
  X,
  Clock,
  AlertCircle,
  Calendar,
  ChevronRight,
  ChevronDown,
  ClipboardList,
  FileText,
  Sun,
  Moon,
  Menu,
  Building2,
  Check,
  Plus,
  Send,
  UserPlus,
} from "lucide-react";

import { useNavigate, useLocation } from "react-router-dom";
import { motion, AnimatePresence } from "framer-motion";
import { useTheme } from "next-themes";
import api, { backendUrl } from "../api";
import { formatDate } from "../utils/dateUtils";
import { useAccount } from "../context/AccountContext";

/* ─── tiny helpers ─────────────────────────────────────────────────────────── */

const NavItem = ({ icon: Icon, label, active, onClick, badgeCount }) => {
  const [hovered, setHovered] = useState(false);

  return (
    <div style={{ position: "relative" }}>
      <motion.button
        onClick={onClick}
        onMouseEnter={() => setHovered(true)}
        onMouseLeave={() => setHovered(false)}
        whileHover={{ scale: 1.05 }}
        whileTap={{ scale: 0.95 }}
        style={{
          display: "flex",
          alignItems: "center",
          gap: "0.35rem",
          padding: active ? "0.45rem 0.85rem" : "0.45rem 0.6rem",
          borderRadius: "9999px",
          border: "none",
          background: active ? "var(--color-card-border)" : "transparent",
          color: active ? "var(--color-text-primary)" : "var(--color-text-muted)",
          fontSize: "0.78rem",
          fontWeight: active ? 700 : 500,
          cursor: "pointer",
          transition: "all 0.25s ease",
          letterSpacing: active ? "0.02em" : "0",
        }}
      >
        <div style={{ position: "relative", display: "inline-flex", alignItems: "center" }}>
          <Icon size={18} strokeWidth={active ? 2.5 : 2} />
          {badgeCount > 0 && (
            <span
              style={{
                position: "absolute",
                top: "-6px",
                right: "-6px",
                background: "#ef4444",
                color: "white",
                borderRadius: "9999px",
                fontSize: "8px",
                fontWeight: "bold",
                height: "14px",
                minWidth: "14px",
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                padding: "0 3px",
                boxShadow: "0 0 0 1.5px var(--color-nav-bg, #0a0f1e)",
              }}
            >
              {badgeCount}
            </span>
          )}
        </div>
        <AnimatePresence>
          {active && (
            <motion.span
              key="label"
              initial={{ opacity: 0, width: 0 }}
              animate={{ opacity: 1, width: "auto" }}
              exit={{ opacity: 0, width: 0 }}
              style={{ overflow: "hidden", whiteSpace: "nowrap" }}
            >
              {label}
            </motion.span>
          )}
        </AnimatePresence>
      </motion.button>

      {/* Sleek Premium Tooltip */}
      <AnimatePresence>
        {hovered && !active && (
          <motion.div
            initial={{ opacity: 0, y: 10, scale: 0.95 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 8, scale: 0.95 }}
            transition={{ duration: 0.15, ease: "easeOut" }}
            style={{
              position: "absolute",
              bottom: "-38px",
              left: "50%",
              transform: "translateX(-50%)",
              background: "rgba(15, 23, 42, 0.92)",
              backdropFilter: "blur(8px)",
              border: "1px solid var(--color-card-border)",
              color: "white",
              padding: "4px 10px",
              borderRadius: "8px",
              fontSize: "10px",
              fontWeight: 700,
              whiteSpace: "nowrap",
              pointerEvents: "none",
              boxShadow: "0 4px 12px rgba(0, 0, 0, 0.5)",
              zIndex: 1010,
              letterSpacing: "0.03em",
            }}
          >
            {label.toUpperCase()}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
};

const MobileNavItem = ({ icon: Icon, label, active, onClick, badgeCount }) => (
  <motion.button
    onClick={onClick}
    whileTap={{ scale: 0.98 }}
    style={{
      display: "flex",
      alignItems: "center",
      justifyContent: "space-between",
      width: "100%",
      padding: "0.75rem 1rem",
      borderRadius: "0.5rem",
      border: "none",
      background: active ? "var(--color-card-border)" : "transparent",
      color: active ? "var(--color-text-primary)" : "var(--color-text-secondary)",
      fontSize: "0.85rem",
      fontWeight: active ? 700 : 500,
      cursor: "pointer",
      textAlign: "left",
      transition: "all 0.2s",
    }}
  >
    <div style={{ display: "flex", alignItems: "center", gap: "0.75rem" }}>
      <Icon size={16} />
      <span>{label}</span>
    </div>
    {badgeCount > 0 && (
      <span
        style={{
          background: "#ef4444",
          color: "white",
          borderRadius: "9999px",
          fontSize: "8px",
          fontWeight: "bold",
          padding: "2px 6px",
        }}
      >
        {badgeCount}
      </span>
    )}
  </motion.button>
);

const MenuLink = ({ icon: Icon, label, onClick, danger = false }) => (
  <button
    onClick={onClick}
    style={{
      display: "flex",
      alignItems: "center",
      gap: "0.75rem",
      width: "100%",
      padding: "0.6rem 0.75rem",
      borderRadius: "0.6rem",
      border: "none",
      background: "transparent",
      color: danger ? "#f87171" : "var(--color-text-secondary)",
      fontSize: "0.82rem",
      fontWeight: 500,
      cursor: "pointer",
      transition: "background 0.2s ease, color 0.2s ease",
      textAlign: "left",
    }}
    onMouseEnter={(e) => {
      e.currentTarget.style.background = "var(--color-card-border)";
      e.currentTarget.style.color = danger ? "#fca5a5" : "var(--color-text-primary)";
    }}
    onMouseLeave={(e) => {
      e.currentTarget.style.background = "transparent";
      e.currentTarget.style.color = danger ? "#f87171" : "var(--color-text-secondary)";
    }}
  >
    <Icon size={17} strokeWidth={1.8} />
    {label}
  </button>
);

/* ─── main component ────────────────────────────────────────────────────────── */

const Navbar = () => {
  const { theme, setTheme } = useTheme();
  const { accountMode, activeCompany, userCompanies, user: contextUser, switchAccountMode, logout: contextLogout } = useAccount();
  const [isProfileOpen, setIsProfileOpen] = useState(false);
  const [isNotificationsOpen, setIsNotificationsOpen] = useState(false);
  const [isMessagesOpen, setIsMessagesOpen] = useState(false);
  const [isAccountSwitcherOpen, setIsAccountSwitcherOpen] = useState(false);
  const [notifications, setNotifications] = useState([]);
  const [conversations, setConversations] = useState([]);
  const [user, setUser] = useState(contextUser);
  const [isSearchExpanded, setIsSearchExpanded] = useState(false);
  const [scrolled, setScrolled] = useState(false);
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false);
  
  const navigate = useNavigate();
  const location = useLocation();
  const searchInputRef = useRef(null);
  const dropdownRef = useRef(null);
  const notificationsRef = useRef(null);
  const messagesRef = useRef(null);
  const accountSwitcherRef = useRef(null);

  /* scroll detection & progress */
  const [scrollProgress, setScrollProgress] = useState(0);

  useEffect(() => {
    const onScroll = () => {
      setScrolled(window.scrollY > 12);
      const totalHeight = document.documentElement.scrollHeight - window.innerHeight;
      if (totalHeight > 0) {
        const pct = (window.scrollY / totalHeight) * 100;
        setScrollProgress(Math.min(100, Math.max(0, pct)));
      } else {
        setScrollProgress(100);
      }
    };
    window.addEventListener("scroll", onScroll, { passive: true });
    onScroll();
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  /* sync user from context & fetch user */
  useEffect(() => {
    setUser(contextUser);
    const fetchUser = async () => {
      const token = localStorage.getItem("access");
      if (!token) {
        setUser(null);
        return;
      }
      try {
        const res = await api.get("me/");
        setUser(res.data);
      } catch (err) {
        console.error("Failed to fetch user in navbar", err);
      }
    };
    if (!contextUser && localStorage.getItem("access")) {
      fetchUser();
    }
  }, [contextUser]);

  /* close dropdown on outside click */
  useEffect(() => {
    const handleClickOutside = (e) => {
      if (dropdownRef.current && !dropdownRef.current.contains(e.target)) {
        setIsProfileOpen(false);
      }
      if (notificationsRef.current && !notificationsRef.current.contains(e.target)) {
        setIsNotificationsOpen(false);
      }
      if (messagesRef.current && !messagesRef.current.contains(e.target)) {
        setIsMessagesOpen(false);
      }
      if (accountSwitcherRef.current && !accountSwitcherRef.current.contains(e.target)) {
        setIsAccountSwitcherOpen(false);
      }
    };
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  const fetchNotifications = async () => {
    if (!localStorage.getItem("access")) return;
    try {
      const res = await api.get("notifications/");
      setNotifications(res.data);
    } catch (err) {
      if (err.response?.status !== 401) {
        console.error("Failed to fetch notifications", err);
      }
    }
  };

  const fetchConversations = async () => {
    if (!localStorage.getItem("access")) return;
    try {
      const endpoint =
        accountMode === "company" && activeCompany?.id
          ? `messages/conversations/?company_id=${activeCompany.id}`
          : "messages/conversations/?mode=personal";
      const res = await api.get(endpoint);
      setConversations(res.data);
    } catch (err) {
      if (err.response?.status !== 401) {
        console.error("Failed to fetch conversations", err);
      }
    }
  };

  useEffect(() => {
    if (localStorage.getItem("access")) {
      fetchNotifications();
      fetchConversations();
      const interval = setInterval(() => {
        if (localStorage.getItem("access")) {
          fetchNotifications();
          fetchConversations();
        }
      }, 12000);
      return () => clearInterval(interval);
    }
  }, [accountMode, activeCompany?.id]);

  const handleMarkAllRead = async () => {
    try {
      await api.post("notifications/mark-all-read/");
      setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })));
    } catch (err) {
      console.error("Failed to mark all as read", err);
    }
  };

  const handleNotificationClick = async (notif) => {
    try {
      if (!notif.is_read) {
        await api.post(`notifications/${notif.id}/mark-read/`);
        setNotifications((prev) =>
          prev.map((n) => (n.id === notif.id ? { ...n, is_read: true } : n))
        );
      }
      setIsNotificationsOpen(false);
      if (notif.target_url) {
        navigate(notif.target_url);
      }
    } catch (err) {
      console.error("Failed to mark notification as read", err);
      setIsNotificationsOpen(false);
      if (notif.target_url) {
        navigate(notif.target_url);
      }
    }
  };

  const handleMarkAsReadAndNavigateToChat = async (notif) => {
    try {
      if (!notif.is_read) {
        await api.post(`notifications/${notif.id}/mark-read/`);
        setNotifications((prev) =>
          prev.map((n) => (n.id === notif.id ? { ...n, is_read: true } : n))
        );
      }
      setIsNotificationsOpen(false);
      navigate("/messages", {
        state: {
          startChatWith: {
            id: notif.sender,
            email: notif.sender_email,
            name: notif.sender_name || notif.sender_email,
            profile_picture: notif.sender_profile_picture
          }
        }
      });
    } catch (err) {
      console.error("Failed to process notification chat click", err);
      setIsNotificationsOpen(false);
      navigate("/messages", {
        state: {
          startChatWith: {
            id: notif.sender,
            email: notif.sender_email,
            name: notif.sender_name || notif.sender_email,
            profile_picture: notif.sender_profile_picture
          }
        }
      });
    }
  };

  const handleLogout = () => {
    if (contextLogout) {
      contextLogout();
    } else {
      localStorage.clear();
      window.dispatchEvent(new Event("xanatz_auth_changed"));
    }
    navigate("/login");
  };

  const getImageUrl = (path) => {
    if (!path) return null;
    if (path.startsWith("http")) return path;
    return `${backendUrl}${path}`;
  };

  const toggleSearch = () => {
    setIsSearchExpanded((prev) => !prev);
    if (!isSearchExpanded) {
      setTimeout(() => searchInputRef.current?.focus(), 100);
    }
  };

  return (
    <motion.header
      initial={{ y: -6, opacity: 0 }}
      animate={{ y: 0, opacity: 1 }}
      transition={{ duration: 0.3, ease: [0.16, 1, 0.3, 1] }}
      style={{
        position: "fixed",
        top: 0,
        left: 0,
        right: 0,
        zIndex: 1000,
        paddingLeft: "clamp(1.25rem, 5vw, 5rem)",
        paddingRight: "clamp(1.25rem, 5vw, 5rem)",
        paddingTop: "0.55rem",
        paddingBottom: "0.55rem",
        backdropFilter: scrolled ? "blur(20px) saturate(180%)" : "blur(0px)",
        WebkitBackdropFilter: scrolled ? "blur(20px) saturate(180%)" : "blur(0px)",
        background: scrolled ? "var(--color-nav-bg)" : "rgba(10, 15, 30, 0)",
        borderBottom: scrolled ? "1px solid var(--color-card-border)" : "1px solid transparent",
        boxShadow: scrolled ? "0 8px 32px rgba(0, 0, 0, 0.4)" : "none",
        transition: "background-color 0.35s cubic-bezier(0.16, 1, 0.3, 1), backdrop-filter 0.35s cubic-bezier(0.16, 1, 0.3, 1), -webkit-backdrop-filter 0.35s cubic-bezier(0.16, 1, 0.3, 1), border-color 0.35s cubic-bezier(0.16, 1, 0.3, 1), box-shadow 0.35s cubic-bezier(0.16, 1, 0.3, 1)",
        fontFamily: "'Outfit', sans-serif",
        willChange: "background-color, backdrop-filter, border-color, box-shadow",
      }}
    >
      {/* ── Dynamic Top Progress Bar ── */}
      <div
        style={{
          position: "absolute",
          top: 0,
          left: 0,
          right: 0,
          height: "1px",
          overflow: "hidden",
          pointerEvents: "none",
          zIndex: 1005,
        }}
      >
        <motion.div
          animate={{ width: `${Math.max(scrollProgress, 5)}%` }}
          transition={{ duration: 0.15, ease: "easeOut" }}
          style={{
            height: "100%",
            background:
              accountMode === "company"
                ? "linear-gradient(90deg, #8b5cf6 0%, #6366f1 50%, #ec4899 100%)"
                : "linear-gradient(90deg, #10b981 0%, #06b6d4 50%, #34d399 100%)",
            boxShadow:
              accountMode === "company"
                ? "0 0 14px rgba(139, 92, 246, 0.9), 0 0 6px rgba(236, 72, 153, 0.9)"
                : "0 0 14px rgba(16, 185, 129, 0.9), 0 0 6px rgba(6, 182, 212, 0.9)",
            position: "relative",
          }}
        >
          <div
            style={{
              position: "absolute",
              right: 0,
              top: "-2px",
              bottom: "-2px",
              width: "12px",
              borderRadius: "50%",
              background: accountMode === "company" ? "#ec4899" : "#34d399",
              boxShadow: accountMode === "company" ? "0 0 14px #ec4899" : "0 0 14px #34d399",
            }}
          />
        </motion.div>
      </div>
      <div
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          maxWidth: "1400px",
          margin: "0 auto",
        }}
      >
        {/* ── Logo ── */}
        <motion.span
          onClick={() => navigate("/feeds")}
          whileHover={{ scale: 1.04 }}
          whileTap={{ scale: 0.96 }}
          style={{
            fontFamily: "'Outfit', sans-serif",
            fontWeight: 900,
            fontSize: "1.15rem",
            letterSpacing: "-0.04em",
            color: "var(--color-text-primary)",
            cursor: "pointer",
            userSelect: "none",
          }}
        >
          XANATZ
          <span
            style={{
              background: "linear-gradient(135deg, #3b82f6, #8b5cf6)",
              WebkitBackgroundClip: "text",
              WebkitTextFillColor: "transparent",
            }}
          >
            .
          </span>
        </motion.span>

        {/* ── Center Nav Items ── */}
        <nav className="display-desktop" style={{ alignItems: "center", gap: "0.15rem" }}>
          {accountMode === "company" ? (
            <>
              <NavItem
                icon={Activity}
                label="Feeds"
                active={location.pathname === "/feeds" || location.pathname === "/"}
                onClick={() => navigate("/feeds")}
              />
              <NavItem
                icon={Building2}
                label="Workspace"
                active={location.pathname === "/dashboard"}
                onClick={() => navigate("/dashboard")}
              />
              <NavItem
                icon={Briefcase}
                label="Openings"
                active={location.pathname.includes("/openings")}
                onClick={() => navigate(activeCompany?.id ? `/company/${activeCompany.id}/openings` : "/dashboard")}
              />
              <NavItem
                icon={FileText}
                label="RFPs"
                active={location.pathname === "/rfps" || (location.pathname.includes("/rfps") && !location.pathname.includes("/company"))}
                onClick={() => navigate("/rfps")}
              />
              <NavItem
                icon={Send}
                label="Proposals"
                active={location.pathname === "/my-rfp-interests"}
                onClick={() => navigate("/my-rfp-interests")}
              />
              <NavItem
                icon={Users}
                label="Team"
                active={location.pathname.includes("/members")}
                onClick={() => navigate(activeCompany?.id ? `/company/${activeCompany.id}/members` : "/dashboard")}
              />
            </>
          ) : (
            <>
              <NavItem
                icon={Activity}
                label="Feeds"
                active={location.pathname === "/feeds" || location.pathname === "/"}
                onClick={() => navigate("/feeds")}
              />
              <NavItem
                icon={Home}
                label="Home"
                active={location.pathname === "/dashboard"}
                onClick={() => navigate("/dashboard")}
              />
              <NavItem
                icon={Briefcase}
                label="Jobs"
                active={location.pathname === "/jobs"}
                onClick={() => navigate("/jobs")}
              />
              <NavItem
                icon={FileText}
                label="RFPs"
                active={location.pathname === "/rfps"}
                onClick={() => navigate("/rfps")}
              />
              <NavItem
                icon={ClipboardList}
                label="Applications"
                active={location.pathname === "/my-applications"}
                onClick={() => navigate("/my-applications")}
              />
              <NavItem
                icon={Send}
                label="Proposals"
                active={location.pathname === "/my-rfp-interests"}
                onClick={() => navigate("/my-rfp-interests")}
              />
              <NavItem
                icon={UserPlus}
                label="Network"
                active={location.pathname === "/connections"}
                onClick={() => navigate("/connections")}
              />
            </>
          )}
          
          {/* Chats / Messages Dropdown */}
          <div ref={messagesRef} style={{ position: "relative" }}>
            <NavItem
              icon={MessageSquare}
              label="Chats"
              active={isMessagesOpen}
              onClick={() => {
                if (!isMessagesOpen) fetchConversations();
                setIsMessagesOpen(!isMessagesOpen);
                setIsNotificationsOpen(false);
                setIsProfileOpen(false);
              }}
              badgeCount={conversations.reduce((acc, c) => acc + (c.unread_count || 0), 0)}
            />
            <AnimatePresence>
              {isMessagesOpen && (
                <motion.div
                  initial={{ opacity: 0, y: 12, scale: 0.95 }}
                  animate={{ opacity: 1, y: 0, scale: 1 }}
                  exit={{ opacity: 0, y: 8, scale: 0.95 }}
                  transition={{ duration: 0.2, type: "spring", stiffness: 320, damping: 26 }}
                  style={{
                    position: "absolute",
                    top: "calc(100% + 0.75rem)",
                    right: 0,
                    width: "320px",
                    zIndex: 2000,
                    borderRadius: "1rem",
                    overflow: "hidden",
                    background: "var(--color-dropdown-bg)",
                    backdropFilter: "blur(40px)",
                    border: "1px solid var(--color-card-border)",
                    boxShadow: "0 24px 48px -12px rgba(0,0,0,0.7), inset 0 1px 0 var(--color-glass)",
                    padding: "0.5rem",
                  }}
                >
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", padding: "0.75rem 0.75rem 0.5rem" }}>
                    <span style={{ fontSize: "0.85rem", fontWeight: 700, color: "var(--color-text-primary)" }}>Messages</span>
                    <button
                      onClick={() => {
                        setIsMessagesOpen(false);
                        navigate("/messages");
                      }}
                      style={{
                        background: "transparent",
                        border: "none",
                        color: "var(--color-accent, #3b82f6)",
                        fontSize: "0.7rem",
                        fontWeight: 600,
                        cursor: "pointer",
                      }}
                    >
                      View all
                    </button>
                  </div>
                  <div style={{ maxHeight: "320px", overflowY: "auto", display: "flex", flexDirection: "column", gap: "0.25rem" }}>
                    {conversations.length === 0 ? (
                      <div style={{ padding: "1.5rem 1rem", textAlign: "center", color: "var(--color-text-muted)", fontSize: "0.75rem" }}>
                        <MessageSquare size={24} style={{ margin: "0 auto 8px", opacity: 0.5 }} />
                        No messages yet
                      </div>
                    ) : (
                      conversations.map((conv) => {
                        const initials = (conv.name || "?")
                          .trim()
                          .split(/\s+/)
                          .map((n) => n[0] || "")
                          .join("")
                          .toUpperCase()
                          .slice(0, 2) || "?";
                        return (
                          <div
                            key={conv.id}
                            onClick={() => {
                              setIsMessagesOpen(false);
                              navigate("/messages", { state: { selectedConversation: conv } });
                            }}
                            style={{
                              display: "flex",
                              gap: "0.75rem",
                              padding: "0.75rem",
                              borderRadius: "0.5rem",
                              background: conv.unread_count > 0 ? "rgba(59,130,246,0.06)" : "transparent",
                              cursor: "pointer",
                              transition: "background 0.2s",
                            }}
                            onMouseEnter={(e) => e.currentTarget.style.background = "var(--color-card-border)"}
                            onMouseLeave={(e) => e.currentTarget.style.background = conv.unread_count > 0 ? "rgba(59,130,246,0.06)" : "transparent"}
                          >
                            {conv.profile_picture ? (
                              <img
                                src={conv.profile_picture}
                                alt=""
                                style={{ width: "32px", height: "32px", borderRadius: "50%", objectFit: "cover", flexShrink: 0 }}
                              />
                            ) : (
                              <div
                                style={{
                                  width: "32px",
                                  height: "32px",
                                  borderRadius: "50%",
                                  background: "linear-gradient(135deg, #3b82f6, #8b5cf6)",
                                  display: "flex",
                                  alignItems: "center",
                                  justifyContent: "center",
                                  color: "white",
                                  fontWeight: "bold",
                                  fontSize: "0.7rem",
                                  flexShrink: 0,
                                }}
                              >
                                {initials}
                              </div>
                            )}
                            <div style={{ flex: 1, minWidth: 0, textAlign: "left" }}>
                              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline", gap: "4px" }}>
                                <div style={{ display: "flex", alignItems: "center", gap: "4px", minWidth: 0 }}>
                                  <span style={{ fontSize: "0.75rem", fontWeight: 700, color: "var(--color-text-primary)", whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>
                                    {conv.name || "Unknown"}
                                  </span>
                                  {conv.is_rfp_chat && (
                                    <span style={{ background: "rgba(139,92,246,0.2)", color: "#c4b5fd", border: "1px solid rgba(139,92,246,0.4)", borderRadius: "4px", fontSize: "8px", padding: "0 4px", fontWeight: "bold", flexShrink: 0 }}>
                                      RFP
                                    </span>
                                  )}
                                </div>
                                <div style={{ display: "flex", alignItems: "center", gap: "5px", flexShrink: 0 }}>
                                  {conv.last_message_time && (
                                    <span style={{ fontSize: "0.62rem", color: "var(--color-text-muted)" }}>
                                      {new Date(conv.last_message_time).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
                                    </span>
                                  )}
                                  {conv.unread_count > 0 && (
                                    <span
                                      style={{
                                        width: "8px",
                                        height: "8px",
                                        borderRadius: "50%",
                                        background: "#ef4444",
                                        display: "inline-block",
                                      }}
                                    />
                                  )}
                                </div>
                              </div>
                              {conv.is_rfp_chat && conv.rfp_title && (
                                <p style={{ margin: "1px 0 0", fontSize: "0.64rem", color: "#a78bfa", whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis", fontWeight: 600 }}>
                                  {conv.rfp_title}
                                </p>
                              )}
                              <p style={{ margin: "2px 0 0", fontSize: "0.7rem", color: "var(--color-text-secondary)", whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>
                                {conv.last_message || "No messages yet"}
                              </p>
                            </div>
                          </div>
                        );
                      })
                    )}
                  </div>
                  <div style={{ borderTop: "1px solid var(--color-card-border)", marginTop: "0.35rem", paddingTop: "0.35rem" }}>
                    <button
                      onClick={() => {
                        setIsMessagesOpen(false);
                        navigate("/messages");
                      }}
                      style={{
                        width: "100%",
                        padding: "0.55rem 0.75rem",
                        borderRadius: "0.5rem",
                        background: "rgba(59, 130, 246, 0.12)",
                        border: "1px solid rgba(59, 130, 246, 0.25)",
                        color: "#60a5fa",
                        fontSize: "0.75rem",
                        fontWeight: 700,
                        cursor: "pointer",
                        transition: "all 0.2s",
                      }}
                      onMouseEnter={(e) => { e.currentTarget.style.background = "rgba(59, 130, 246, 0.22)"; }}
                      onMouseLeave={(e) => { e.currentTarget.style.background = "rgba(59, 130, 246, 0.12)"; }}
                    >
                      View All Messages ({conversations.length}) →
                    </button>
                  </div>
                </motion.div>
              )}
            </AnimatePresence>
          </div>

          {/* Alerts / Notifications Dropdown */}
          <div ref={notificationsRef} style={{ position: "relative" }}>
            <NavItem
              icon={Bell}
              label="Alerts"
              active={isNotificationsOpen}
              onClick={() => {
                setIsNotificationsOpen(!isNotificationsOpen);
                setIsMessagesOpen(false);
                setIsProfileOpen(false);
              }}
              badgeCount={notifications.filter((n) => !n.is_read).length}
            />
            <AnimatePresence>
              {isNotificationsOpen && (
                <motion.div
                  initial={{ opacity: 0, y: 12, scale: 0.95 }}
                  animate={{ opacity: 1, y: 0, scale: 1 }}
                  exit={{ opacity: 0, y: 8, scale: 0.95 }}
                  transition={{ duration: 0.2, type: "spring", stiffness: 320, damping: 26 }}
                  style={{
                    position: "absolute",
                    top: "calc(100% + 0.75rem)",
                    right: 0,
                    width: "320px",
                    zIndex: 2000,
                    borderRadius: "1rem",
                    overflow: "hidden",
                    background: "var(--color-dropdown-bg)",
                    backdropFilter: "blur(40px)",
                    border: "1px solid var(--color-card-border)",
                    boxShadow: "0 24px 48px -12px rgba(0,0,0,0.7), inset 0 1px 0 var(--color-glass)",
                    padding: "0.5rem",
                  }}
                >
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", padding: "0.75rem 0.75rem 0.5rem" }}>
                    <span style={{ fontSize: "0.85rem", fontWeight: 700, color: "var(--color-text-primary)" }}>Alerts</span>
                    {notifications.some((n) => !n.is_read) && (
                      <button
                        onClick={handleMarkAllRead}
                        style={{
                          background: "transparent",
                          border: "none",
                          color: "var(--color-accent, #3b82f6)",
                          fontSize: "0.7rem",
                          fontWeight: 600,
                          cursor: "pointer",
                        }}
                      >
                        Mark all as read
                      </button>
                    )}
                  </div>
                  <div style={{ maxHeight: "280px", overflowY: "auto", display: "flex", flexDirection: "column", gap: "0.25rem" }}>
                    {notifications.length === 0 ? (
                      <div style={{ padding: "1.5rem 1rem", textAlign: "center", color: "var(--color-text-muted)", fontSize: "0.75rem" }}>
                        <Bell size={24} style={{ margin: "0 auto 8px", opacity: 0.5 }} />
                        No notifications yet
                      </div>
                    ) : (
                      notifications.map((notif) => (
                        <div
                          key={notif.id}
                          onClick={() => handleNotificationClick(notif)}
                          style={{
                            display: "flex",
                            gap: "0.75rem",
                            padding: "0.75rem",
                            borderRadius: "0.5rem",
                            cursor: "pointer",
                            background: notif.is_read ? "transparent" : "rgba(59,130,246,0.06)",
                            transition: "background 0.2s",
                          }}
                          onMouseEnter={(e) => e.currentTarget.style.background = "var(--color-card-border)"}
                          onMouseLeave={(e) => e.currentTarget.style.background = notif.is_read ? "transparent" : "rgba(59,130,246,0.06)"}
                        >
                          <div style={{ position: "relative", top: "2px" }}>
                            <div
                              style={{
                                width: "8px",
                                height: "8px",
                                borderRadius: "50%",
                                background: notif.is_read ? "transparent" : "#ef4444",
                              }}
                            />
                          </div>
                          <div style={{ display: "flex", gap: "8px", alignItems: "center", width: "100%" }}>
                            <div style={{ flex: 1, minWidth: 0, textAlign: "left" }}>
                              <p style={{ margin: 0, fontSize: "0.75rem", color: notif.is_read ? "var(--color-text-secondary)" : "var(--color-text-primary)", lineHeight: "1.4" }}>
                                {notif.message}
                              </p>
                              <span style={{ fontSize: "0.65rem", color: "var(--color-text-muted)", display: "block", marginTop: "4px" }}>
                                {new Date(notif.created_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })} · {formatDate(notif.created_at)}
                              </span>
                            </div>
                            {notif.sender && (
                              <button
                                onClick={(e) => {
                                  e.stopPropagation();
                                  handleMarkAsReadAndNavigateToChat(notif);
                                }}
                                style={{
                                  background: "rgba(59, 130, 246, 0.1)",
                                  border: "none",
                                  borderRadius: "0.35rem",
                                  padding: "6px",
                                  color: "var(--color-accent, #3b82f6)",
                                  cursor: "pointer",
                                  display: "flex",
                                  alignItems: "center",
                                  justifyContent: "center",
                                  transition: "all 0.2s",
                                  flexShrink: 0,
                                }}
                                onMouseEnter={(el) => el.currentTarget.style.background = "rgba(59, 130, 246, 0.25)"}
                                onMouseLeave={(el) => el.currentTarget.style.background = "rgba(59, 130, 246, 0.1)"}
                                title="Chat with user"
                              >
                                <MessageSquare size={14} />
                              </button>
                            )}
                          </div>
                        </div>
                      ))
                    )}
                  </div>
                  <div
                    style={{
                      borderTop: "1px solid var(--color-card-border)",
                      marginTop: "0.5rem",
                      paddingTop: "0.5rem",
                      textAlign: "center",
                    }}
                  >
                    <button
                      onClick={() => {
                        setIsNotificationsOpen(false);
                        navigate("/notifications");
                      }}
                      style={{
                        width: "100%",
                        padding: "0.5rem",
                        borderRadius: "0.5rem",
                        border: "none",
                        background: "rgba(59, 130, 246, 0.1)",
                        color: "var(--color-accent, #3b82f6)",
                        fontSize: "0.75rem",
                        fontWeight: 700,
                        cursor: "pointer",
                        display: "flex",
                        alignItems: "center",
                        justifyContent: "center",
                        gap: "0.35rem",
                        transition: "all 0.2s ease",
                      }}
                      onMouseEnter={(e) => (e.currentTarget.style.background = "rgba(59, 130, 246, 0.2)")}
                      onMouseLeave={(e) => (e.currentTarget.style.background = "rgba(59, 130, 246, 0.1)")}
                    >
                      <span>View all notifications</span>
                      <ChevronRight size={14} />
                    </button>
                  </div>
                </motion.div>
              )}
            </AnimatePresence>
          </div>
        </nav>

        {/* ── Right: Search + Avatar ── */}
        <div style={{ display: "flex", alignItems: "center", gap: "0.75rem" }}>
          {/* Expandable search */}
          <motion.div
            animate={{ width: isSearchExpanded ? "200px" : "34px" }}
            transition={{ duration: 0.35, ease: [0.4, 0, 0.2, 1] }}
            style={{
              display: "flex",
              alignItems: "center",
              overflow: "hidden",
              borderRadius: "9999px",
              border: "1px solid var(--color-card-border)",
              background: "var(--color-glass)",
              height: "34px",
              flexShrink: 0,
            }}
          >
            <button
              onClick={toggleSearch}
              style={{
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                flexShrink: 0,
                width: "32px",
                height: "32px",
                background: "transparent",
                border: "none",
                color: "var(--color-text-secondary)",
                cursor: "pointer",
                borderRadius: "9999px",
              }}
            >
              {isSearchExpanded ? <X size={16} /> : <Search size={16} />}
            </button>
            <AnimatePresence>
              {isSearchExpanded && (
                <motion.input
                  key="search-input"
                  ref={searchInputRef}
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  exit={{ opacity: 0 }}
                  placeholder="Search Xanatz…"
                  onBlur={() => setIsSearchExpanded(false)}
                  style={{
                    flex: 1,
                    background: "transparent",
                    border: "none",
                    outline: "none",
                    color: "white",
                    fontSize: "0.78rem",
                    paddingRight: "0.75rem",
                    fontFamily: "'Outfit', sans-serif",
                  }}
                />
              )}
            </AnimatePresence>
          </motion.div>

          {/* Account Switcher Pill */}
          {user && (
            <div ref={accountSwitcherRef} style={{ position: "relative" }}>
              <motion.button
                onClick={() => {
                  setIsAccountSwitcherOpen(!isAccountSwitcherOpen);
                  setIsProfileOpen(false);
                  setIsNotificationsOpen(false);
                  setIsMessagesOpen(false);
                }}
                whileHover={{ scale: 1.03 }}
                whileTap={{ scale: 0.97 }}
                style={{
                  display: "flex",
                  alignItems: "center",
                  gap: "0.45rem",
                  padding: "0.38rem 0.85rem",
                  borderRadius: "9999px",
                  border: accountMode === "company"
                    ? "1px solid rgba(139, 92, 246, 0.5)"
                    : "1px solid rgba(16, 185, 129, 0.5)",
                  background: accountMode === "company"
                    ? "linear-gradient(135deg, rgba(139, 92, 246, 0.18), rgba(88, 28, 135, 0.25))"
                    : "linear-gradient(135deg, rgba(16, 185, 129, 0.18), rgba(6, 78, 59, 0.25))",
                  color: accountMode === "company"
                    ? "#c084fc"
                    : "#34d399",
                  fontSize: "0.75rem",
                  fontWeight: 800,
                  letterSpacing: "0.03em",
                  cursor: "pointer",
                  transition: "all 0.25s ease",
                  boxShadow: accountMode === "company"
                    ? "0 0 16px rgba(139, 92, 246, 0.3)"
                    : "0 0 16px rgba(16, 185, 129, 0.3)",
                }}
              >
                {accountMode === "company" ? (
                  <>
                    <span style={{ width: "8px", height: "8px", borderRadius: "50%", background: "#a855f7", boxShadow: "0 0 8px #a855f7" }} />
                    <Building2 size={14} color="#c084fc" />
                    <span style={{ maxWidth: "120px", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                      COMPANY: {activeCompany?.name || "Company"}
                    </span>
                  </>
                ) : (
                  <>
                    <span style={{ width: "8px", height: "8px", borderRadius: "50%", background: "#10b981", boxShadow: "0 0 8px #10b981" }} />
                    <User size={14} color="#34d399" />
                    <span>PERSONAL MODE</span>
                  </>
                )}
                <ChevronDown size={12} style={{ opacity: 0.8 }} />
              </motion.button>

              <AnimatePresence>
                {isAccountSwitcherOpen && (
                  <motion.div
                    initial={{ opacity: 0, y: 12, scale: 0.95 }}
                    animate={{ opacity: 1, y: 0, scale: 1 }}
                    exit={{ opacity: 0, y: 8, scale: 0.95 }}
                    transition={{ duration: 0.2, type: "spring", stiffness: 320, damping: 26 }}
                    style={{
                      position: "absolute",
                      top: "calc(100% + 0.75rem)",
                      right: 0,
                      width: "290px",
                      zIndex: 2000,
                      borderRadius: "1.2rem",
                      overflow: "hidden",
                      background: "var(--color-dropdown-bg)",
                      backdropFilter: "blur(40px)",
                      border: "1px solid var(--color-card-border)",
                      boxShadow: "0 24px 48px -12px rgba(0,0,0,0.8), inset 0 1px 0 var(--color-glass)",
                      padding: "0.6rem",
                    }}
                  >
                    <div style={{ padding: "0.5rem 0.75rem 0.4rem", borderBottom: "1px solid var(--color-card-border)" }}>
                      <span style={{ fontSize: "0.68rem", fontWeight: 800, color: "var(--color-text-muted)", textTransform: "uppercase", letterSpacing: "0.08em" }}>
                        Active Profile Context
                      </span>
                    </div>

                    <div style={{ display: "flex", flexDirection: "column", gap: "0.4rem", marginTop: "0.4rem" }}>
                      {/* Personal Account Card */}
                      <button
                        onClick={() => {
                          switchAccountMode("personal");
                          setIsAccountSwitcherOpen(false);
                          navigate("/feeds");
                        }}
                        style={{
                          display: "flex",
                          alignItems: "center",
                          justifyContent: "space-between",
                          width: "100%",
                          padding: "0.75rem",
                          borderRadius: "0.75rem",
                          border: accountMode === "personal"
                            ? "1px solid rgba(16, 185, 129, 0.4)"
                            : "1px solid var(--color-card-border)",
                          background: accountMode === "personal"
                            ? "linear-gradient(135deg, rgba(16, 185, 129, 0.15), rgba(6, 78, 59, 0.2))"
                            : "transparent",
                          color: accountMode === "personal" ? "#34d399" : "var(--color-text-secondary)",
                          fontSize: "0.8rem",
                          fontWeight: accountMode === "personal" ? 700 : 500,
                          cursor: "pointer",
                          transition: "all 0.2s ease",
                        }}
                        onMouseEnter={(e) => {
                          if (accountMode !== "personal") e.currentTarget.style.background = "var(--color-card-border)";
                        }}
                        onMouseLeave={(e) => {
                          if (accountMode !== "personal") e.currentTarget.style.background = "transparent";
                        }}
                      >
                        <div style={{ display: "flex", alignItems: "center", gap: "0.75rem" }}>
                          <div
                            style={{
                              width: "32px",
                              height: "32px",
                              borderRadius: "50%",
                              background: "rgba(16, 185, 129, 0.2)",
                              border: "1px solid rgba(16, 185, 129, 0.3)",
                              display: "flex",
                              alignItems: "center",
                              justifyContent: "center",
                            }}
                          >
                            <User size={16} color="#34d399" />
                          </div>
                          <div style={{ textAlign: "left" }}>
                            <div style={{ fontWeight: 700, color: "var(--color-text-primary)", fontSize: "0.82rem" }}>
                              Personal Profile
                            </div>
                            <div style={{ fontSize: "0.68rem", color: "var(--color-text-muted)" }}>
                              {user.email}
                            </div>
                          </div>
                        </div>
                        {accountMode === "personal" && (
                          <div style={{ display: "flex", alignItems: "center", gap: "4px", background: "rgba(16,185,129,0.2)", color: "#34d399", padding: "2px 8px", borderRadius: "9999px", fontSize: "10px", fontWeight: "bold" }}>
                            <Check size={12} /> Active
                          </div>
                        )}
                      </button>

                      {/* Companies Options */}
                      {userCompanies.length > 0 ? (
                        <>
                          <div style={{ padding: "0.4rem 0.75rem 0.2rem", borderTop: "1px solid var(--color-card-border)", marginTop: "0.2rem" }}>
                            <span style={{ fontSize: "0.65rem", fontWeight: 800, color: "var(--color-text-muted)", textTransform: "uppercase", letterSpacing: "0.08em" }}>
                              Company Workspaces ({userCompanies.length})
                            </span>
                          </div>

                          {userCompanies.map((comp) => {
                            const isSelected = accountMode === "company" && String(activeCompany?.id) === String(comp.id);
                            return (
                              <button
                                key={comp.id}
                                onClick={() => {
                                  switchAccountMode("company", comp);
                                  setIsAccountSwitcherOpen(false);
                                  navigate("/feeds");
                                }}
                                style={{
                                  display: "flex",
                                  alignItems: "center",
                                  justifyContent: "space-between",
                                  width: "100%",
                                  padding: "0.75rem",
                                  borderRadius: "0.75rem",
                                  border: isSelected
                                    ? "1px solid rgba(139, 92, 246, 0.4)"
                                    : "1px solid var(--color-card-border)",
                                  background: isSelected
                                    ? "linear-gradient(135deg, rgba(139, 92, 246, 0.15), rgba(88, 28, 135, 0.2))"
                                    : "transparent",
                                  color: isSelected ? "#c084fc" : "var(--color-text-secondary)",
                                  fontSize: "0.8rem",
                                  fontWeight: isSelected ? 700 : 500,
                                  cursor: "pointer",
                                  transition: "all 0.2s ease",
                                }}
                                onMouseEnter={(e) => {
                                  if (!isSelected) e.currentTarget.style.background = "var(--color-card-border)";
                                }}
                                onMouseLeave={(e) => {
                                  if (!isSelected) e.currentTarget.style.background = "transparent";
                                }}
                              >
                                <div style={{ display: "flex", alignItems: "center", gap: "0.75rem", minWidth: 0 }}>
                                  <div
                                    style={{
                                      width: "32px",
                                      height: "32px",
                                      borderRadius: "50%",
                                      background: "rgba(139, 92, 246, 0.2)",
                                      border: "1px solid rgba(139, 92, 246, 0.3)",
                                      display: "flex",
                                      alignItems: "center",
                                      justifyContent: "center",
                                      flexShrink: 0,
                                    }}
                                  >
                                    <Building2 size={16} color="#c084fc" />
                                  </div>
                                  <div style={{ textAlign: "left", minWidth: 0 }}>
                                    <div style={{ fontWeight: 700, color: "var(--color-text-primary)", fontSize: "0.82rem", whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>
                                      {comp.name}
                                    </div>
                                    <div style={{ fontSize: "0.68rem", color: "var(--color-text-muted)" }}>
                                      {comp.is_owner ? "Owner" : comp.access_role || "Member"}
                                    </div>
                                  </div>
                                </div>
                                {isSelected ? (
                                  <div style={{ display: "flex", alignItems: "center", gap: "4px", background: "rgba(139,92,246,0.2)", color: "#c084fc", padding: "2px 8px", borderRadius: "9999px", fontSize: "10px", fontWeight: "bold" }}>
                                    <Check size={12} /> Active
                                  </div>
                                ) : (
                                  <span style={{ fontSize: "0.7rem", color: "var(--color-accent, #3b82f6)", fontWeight: 600 }}>
                                    Switch
                                  </span>
                                )}
                              </button>
                            );
                          })}
                        </>
                      ) : (
                        <div style={{ borderTop: "1px solid var(--color-card-border)", marginTop: "0.35rem", paddingTop: "0.5rem" }}>
                          <button
                            onClick={() => {
                              setIsAccountSwitcherOpen(false);
                              navigate("/profile");
                            }}
                            style={{
                              display: "flex",
                              alignItems: "center",
                              gap: "0.5rem",
                              width: "100%",
                              padding: "0.65rem 0.75rem",
                              borderRadius: "0.6rem",
                              border: "1px dashed var(--color-card-border)",
                              background: "transparent",
                              color: "var(--color-accent, #3b82f6)",
                              fontSize: "0.75rem",
                              fontWeight: 600,
                              cursor: "pointer",
                              transition: "all 0.2s ease",
                            }}
                            onMouseEnter={(e) => (e.currentTarget.style.background = "rgba(59, 130, 246, 0.08)")}
                            onMouseLeave={(e) => (e.currentTarget.style.background = "transparent")}
                          >
                            <Plus size={14} />
                            <span>Create Company Workspace</span>
                          </button>
                        </div>
                      )}
                    </div>
                  </motion.div>
                )}
              </AnimatePresence>
            </div>
          )}

          {/* Avatar + dropdown */}
          <div ref={dropdownRef} style={{ position: "relative" }}>
            <motion.button
              onClick={() => setIsProfileOpen((prev) => !prev)}
              whileHover={{ scale: 1.05 }}
              whileTap={{ scale: 0.95 }}
              style={{
                width: "34px",
                height: "34px",
                borderRadius: "9999px",
                border: "1.5px solid transparent",
                background:
                  "linear-gradient(#0a0f1e, #0a0f1e) padding-box, linear-gradient(135deg, #3b82f6, #8b5cf6) border-box",
                cursor: "pointer",
                padding: 0,
                overflow: "hidden",
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                flexShrink: 0,
              }}
            >
              {user?.profile?.profile_picture ? (
                <img
                  src={getImageUrl(user.profile.profile_picture)}
                  alt="avatar"
                  style={{ width: "100%", height: "100%", objectFit: "cover", borderRadius: "9999px" }}
                />
              ) : (
                <User size={18} color="var(--color-text-primary)" />
              )}
            </motion.button>

            <AnimatePresence>
              {isProfileOpen && (
                <motion.div
                  className="profile-dropdown-card"
                  initial={{ opacity: 0, y: 12, scale: 0.95 }}
                  animate={{ opacity: 1, y: 0, scale: 1 }}
                  exit={{ opacity: 0, y: 8, scale: 0.95 }}
                  transition={{ duration: 0.2, type: "spring", stiffness: 320, damping: 26 }}
                  style={{
                    position: "absolute",
                    top: "calc(100% + 0.75rem)",
                    zIndex: 2000,
                    borderRadius: "1rem",
                    overflow: "hidden",
                    background: "var(--color-dropdown-bg)",
                    backdropFilter: "blur(40px)",
                    border: "1px solid var(--color-card-border)",
                    boxShadow: "0 24px 48px -12px rgba(0,0,0,0.7), inset 0 1px 0 var(--color-glass)",
                  }}
                >
                  {/* User info block */}
                  <div
                    style={{
                      padding: "1.25rem",
                      position: "relative",
                      overflow: "hidden",
                      borderBottom: "1px solid var(--color-card-border)",
                    }}
                  >
                    {/* decorative orb */}
                    <div
                      style={{
                        position: "absolute",
                        top: "-30px",
                        right: "-30px",
                        width: "100px",
                        height: "100px",
                        background: "#8b5cf6",
                        filter: "blur(55px)",
                        opacity: 0.25,
                        borderRadius: "9999px",
                        pointerEvents: "none",
                      }}
                    />
                    <div style={{ display: "flex", alignItems: "center", gap: "1rem", position: "relative", zIndex: 1 }}>
                      {/* Avatar */}
                      <div
                        style={{
                          width: "52px",
                          height: "52px",
                          borderRadius: "9999px",
                          border: "1.5px solid transparent",
                          background:
                            "linear-gradient(var(--color-surface), var(--color-surface)) padding-box, linear-gradient(135deg, #3b82f6, #8b5cf6) border-box",
                          overflow: "hidden",
                          display: "flex",
                          alignItems: "center",
                          justifyContent: "center",
                          flexShrink: 0,
                        }}
                      >
                        {user?.profile?.profile_picture ? (
                          <img
                            src={getImageUrl(user.profile.profile_picture)}
                            alt="avatar"
                            style={{ width: "100%", height: "100%", objectFit: "cover" }}
                          />
                        ) : (
                          <User size={24} color="var(--color-text-primary)" />
                        )}
                      </div>

                      <div style={{ flex: 1, minWidth: 0 }}>
                        <p
                          style={{
                            margin: 0,
                            color: "var(--color-text-primary)",
                            fontWeight: 700,
                            fontSize: "0.95rem",
                            lineHeight: 1.2,
                            whiteSpace: "nowrap",
                            overflow: "hidden",
                            textOverflow: "ellipsis",
                          }}
                        >
                          {user?.first_name} {user?.last_name}
                        </p>
                        <p
                          style={{
                            margin: "0.3rem 0 0",
                            background: "linear-gradient(135deg, #3b82f6, #8b5cf6)",
                            WebkitBackgroundClip: "text",
                            WebkitTextFillColor: "transparent",
                            fontSize: "0.75rem",
                            fontWeight: 600,
                            whiteSpace: "nowrap",
                            overflow: "hidden",
                            textOverflow: "ellipsis",
                          }}
                        >
                          {user?.profile?.headline || "Professional at Xanatz"}
                        </p>
                      </div>
                    </div>

                    {/* View Profile button */}
                    <motion.button
                      whileHover={{ scale: 1.02 }}
                      whileTap={{ scale: 0.98 }}
                      onClick={() => {
                        setIsProfileOpen(false);
                        navigate("/profile");
                      }}
                      style={{
                        display: "flex",
                        alignItems: "center",
                        justifyContent: "center",
                        width: "100%",
                        marginTop: "1rem",
                        padding: "0.55rem 1rem",
                        borderRadius: "9999px",
                        border: "1px solid var(--color-card-border)",
                        background: "var(--color-glass)",
                        color: "var(--color-text-primary)",
                        fontSize: "0.78rem",
                        fontWeight: 700,
                        letterSpacing: "0.05em",
                        textTransform: "uppercase",
                        cursor: "pointer",
                        transition: "all 0.2s ease",
                        fontFamily: "'Outfit', sans-serif",
                        position: "relative",
                        zIndex: 1,
                      }}
                      onMouseEnter={(e) => {
                        e.currentTarget.style.background = "var(--color-card-border)";
                        e.currentTarget.style.borderColor = "var(--color-card-border)";
                      }}
                      onMouseLeave={(e) => {
                        e.currentTarget.style.background = "var(--color-glass)";
                        e.currentTarget.style.borderColor = "var(--color-card-border)";
                      }}
                    >
                      View Profile
                    </motion.button>
                  </div>

                  {/* Menu links */}
                  <div style={{ padding: "0.5rem" }}>
                    {user?.is_staff && (
                      <MenuLink
                        icon={LayoutDashboard}
                        label="Admin Dashboard"
                        onClick={() => {
                          setIsProfileOpen(false);
                          navigate("/admin");
                        }}
                      />
                    )}
                    <MenuLink
                      icon={ClipboardList}
                      label="My Applications"
                      onClick={() => {
                        setIsProfileOpen(false);
                        navigate("/my-applications");
                      }}
                    />
                    <MenuLink
                      icon={Activity}
                      label="My Activity & Insights"
                      onClick={() => {
                        setIsProfileOpen(false);
                        navigate("/profile?tab=activity");
                      }}
                    />
                    <MenuLink
                      icon={theme === "light" ? Moon : Sun}
                      label={theme === "light" ? "Dark Mode" : "Light Mode"}
                      onClick={() => {
                        setTheme(theme === "light" ? "dark" : "light");
                      }}
                    />
                    <MenuLink icon={HelpCircle} label="Help & Support" />
                    <div style={{ height: "1px", background: "var(--color-card-border)", margin: "0.4rem 0.5rem" }} />
                    <MenuLink icon={LogOut} label="Sign Out" danger onClick={handleLogout} />
                  </div>
                </motion.div>
              )}
            </AnimatePresence>
          </div>

          {/* Mobile Menu Toggle Button */}
          <div className="display-mobile">
            <motion.button
              onClick={() => setIsMobileMenuOpen(!isMobileMenuOpen)}
              whileHover={{ scale: 1.05 }}
              whileTap={{ scale: 0.95 }}
              style={{
                width: "34px",
                height: "34px",
                borderRadius: "9999px",
                border: "1px solid var(--color-card-border)",
                background: "var(--color-glass)",
                cursor: "pointer",
                padding: 0,
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                color: "var(--color-text-secondary)",
                flexShrink: 0,
              }}
            >
              {isMobileMenuOpen ? <X size={18} /> : <Menu size={18} />}
            </motion.button>
          </div>
        </div>
      </div>

      {/* ── Mobile Menu Dropdown list ── */}
      <AnimatePresence>
        {isMobileMenuOpen && (
          <motion.div
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: "auto" }}
            exit={{ opacity: 0, height: 0 }}
            transition={{ duration: 0.25, ease: "easeInOut" }}
            style={{
              position: "absolute",
              top: "100%",
              left: 0,
              right: 0,
              background: "var(--color-dropdown-bg)",
              backdropFilter: "blur(24px)",
              borderBottom: "1px solid var(--color-card-border)",
              boxShadow: "0 10px 30px rgba(0,0,0,0.5)",
              padding: "1rem",
              display: "flex",
              flexDirection: "column",
              gap: "0.5rem",
              zIndex: 999,
            }}
            className="display-mobile"
          >
            {accountMode === "company" ? (
              <>
                <MobileNavItem icon={Activity} label="Feeds" active={location.pathname === "/feeds" || location.pathname === "/"} onClick={() => { navigate("/feeds"); setIsMobileMenuOpen(false); }} />
                <MobileNavItem icon={Building2} label="Workspace" active={location.pathname === "/dashboard"} onClick={() => { navigate("/dashboard"); setIsMobileMenuOpen(false); }} />
                <MobileNavItem icon={Briefcase} label="Manage Openings" active={location.pathname.includes("/openings")} onClick={() => { navigate(activeCompany?.id ? `/company/${activeCompany.id}/openings` : "/dashboard"); setIsMobileMenuOpen(false); }} />
                <MobileNavItem icon={FileText} label="RFPs" active={location.pathname === "/rfps" || (location.pathname.includes("/rfps") && !location.pathname.includes("/company"))} onClick={() => { navigate("/rfps"); setIsMobileMenuOpen(false); }} />
                <MobileNavItem icon={Send} label="Proposals" active={location.pathname === "/my-rfp-interests"} onClick={() => { navigate("/my-rfp-interests"); setIsMobileMenuOpen(false); }} />
                <MobileNavItem icon={Users} label="Team Members" active={location.pathname.includes("/members")} onClick={() => { navigate(activeCompany?.id ? `/company/${activeCompany.id}/members` : "/dashboard"); setIsMobileMenuOpen(false); }} />
              </>
            ) : (
              <>
                <MobileNavItem icon={Activity} label="Feeds" active={location.pathname === "/feeds" || location.pathname === "/"} onClick={() => { navigate("/feeds"); setIsMobileMenuOpen(false); }} />
                <MobileNavItem icon={Home} label="Home" active={location.pathname === "/dashboard"} onClick={() => { navigate("/dashboard"); setIsMobileMenuOpen(false); }} />
                <MobileNavItem icon={Briefcase} label="Jobs" active={location.pathname === "/jobs"} onClick={() => { navigate("/jobs"); setIsMobileMenuOpen(false); }} />
                <MobileNavItem icon={FileText} label="RFPs" active={location.pathname === "/rfps"} onClick={() => { navigate("/rfps"); setIsMobileMenuOpen(false); }} />
                <MobileNavItem icon={ClipboardList} label="Applications" active={location.pathname === "/my-applications"} onClick={() => { navigate("/my-applications"); setIsMobileMenuOpen(false); }} />
                <MobileNavItem icon={Send} label="Proposals" active={location.pathname === "/my-rfp-interests"} onClick={() => { navigate("/my-rfp-interests"); setIsMobileMenuOpen(false); }} />
              </>
            )}
            <MobileNavItem icon={MessageSquare} label="Chats" active={location.pathname === "/messages"} onClick={() => { navigate("/messages"); setIsMobileMenuOpen(false); }} />
            <MobileNavItem icon={Bell} label="Notifications" active={location.pathname === "/notifications"} onClick={() => { navigate("/notifications"); setIsMobileMenuOpen(false); }} badgeCount={notifications.filter((n) => !n.is_read).length} />
          </motion.div>
        )}
      </AnimatePresence>
    </motion.header>
  );
};

export default Navbar;
