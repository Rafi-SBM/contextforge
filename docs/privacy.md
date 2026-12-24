# Privacy

Store concise reusable lessons and source context only when needed for future decisions. Do not store hidden chain-of-thought, credentials, or unnecessary personal data. API memory writes and engine write-back pass through a conservative redaction hook for bearer/API-key/token/secret patterns, email addresses, and phone-like values. Treat this as a baseline filter, not a compliance boundary: production deployments still need data classification, retention controls, access auditing, and provider-specific DLP.
