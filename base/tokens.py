from django.contrib.auth.tokens import PasswordResetTokenGenerator
import secrets
import string

class EmailVerificationTokenGenerator(PasswordResetTokenGenerator):
    def _make_hash_value(self, user, timestamp):
        return (
            str(user.pk) + str(timestamp) + 
            str(user.email_verified)
        )

email_verification_token = EmailVerificationTokenGenerator()

def generate_verification_code():
    return ''.join(secrets.choice(string.digits) for _ in range(6))
