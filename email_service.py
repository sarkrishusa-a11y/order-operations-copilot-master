class EmailService:
    async def send_email(self, recipient: str, subject: str, body: str) -> dict:
        """
        Send an email via the configured provider.

        :param recipient:   Email address of the recipient
        :param subject:     Subject line of the email
        :param body:        Body content (plain text or HTML)
        :return:            A dict confirming send details (e.g., message_id)
        """
        # TODO: Replace this stub with real integration (SMTP / API call)
        print(f"Sending email to {recipient}:")
        print(f"Subject: {subject}")
        print(f"Body:\n{body}\n")

        # For now, return a minimal stub response
        return {
            "recipient": recipient,
            "subject": subject,
            # you might include "message_id" or provider response here
        }
