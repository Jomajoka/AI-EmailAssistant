const ERROR_MESSAGES: Record<string, string> = {
  access_denied: "Google sign-in was cancelled.",
  missing_scope:
    "EmailAssist needs permission to read your Gmail. Please sign in again and allow access.",
  invalid_state: "That sign-in link has expired. Please try again.",
  oauth_failed: "Sign-in failed. Please try again.",
  reauth_required: "Your Google access has expired or was revoked. Please sign in again.",
};

/** The message to show on /login for its query string, or null. */
export function loginMessage(params: URLSearchParams): string | null {
  const error = params.get("error");
  if (error) return ERROR_MESSAGES[error] ?? ERROR_MESSAGES.oauth_failed;
  if (params.get("expired")) return "Your session has expired. Please sign in again.";
  return null;
}
