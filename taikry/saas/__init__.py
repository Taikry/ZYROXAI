"""
ZYROX AI SaaS Platform Package
Exposes core authentication, trial enforcement, entitlement gating, and administrative services.
"""

from taikry.saas.security import (
    hash_password,
    verify_password,
    generate_session_token,
    hash_token,
    auth_rate_limiter,
    get_user_roles,
    get_user_permissions,
    has_permission,
    has_role,
    get_current_user,
    get_current_user_optional,
    get_current_admin,
    get_current_super_admin,
    get_authenticated_user_from_request,
    parse_user_agent_simple,
    format_relative_time,
    require_permission,
    require_role
)
from taikry.saas.auth_service import (
    sign_up_user,
    login_user,
    authenticate_session,
    logout_user,
    refresh_user_session,
    verify_email_token,
    request_password_reset,
    reset_password,
    delete_user_account
)
from taikry.saas.trial_service import (
    grant_14_day_trial,
    get_user_trial_status
)
from taikry.saas.entitlement_service import (
    get_all_plans,
    get_user_entitlement,
    check_and_consume_quota,
    check_feature_access,
    finalize_ai_usage_telemetry,
    init_default_plans
)
from taikry.saas.plan_service import (
    calculate_checkout_quote,
    check_ai_provider_access,
    compute_smart_upgrade_hint,
    estimate_llm_cost_usd,
    generate_referral_code_for_user,
    get_ai_routing_policy,
    recommend_best_plan,
    record_referral_on_signup,
    validate_promo_code,
)
from taikry.saas.renewal_service import run_subscription_lifecycle_sweep
from taikry.saas.telegram_link_service import (
    generate_telegram_linking_token,
    process_telegram_webhook_linking,
    unlink_telegram_account,
    get_telegram_link_status,
    update_notification_preferences
)
from taikry.saas.support_service import (
    create_support_ticket,
    get_user_tickets,
    admin_list_all_tickets,
    admin_reply_ticket
)
from taikry.saas.admin_service import (
    is_admin_user,
    bootstrap_admin_if_needed,
    admin_list_users,
    admin_set_user_status,
    admin_override_user_subscription,
    admin_get_analytics_summary,
    admin_get_audit_logs
)
from taikry.saas.billing_adapter import billing_adapter
from taikry.saas.telegram_oidc import (
    is_telegram_login_configured,
    get_configured_bot_username,
    get_default_redirect_uri,
    get_telegram_login_status,
    build_telegram_authorization_url,
    exchange_code_for_tokens,
    validate_id_token,
    authenticate_or_create_telegram_user,
    issue_telegram_session,
    auth_state_store,
    jwks_cache
)

