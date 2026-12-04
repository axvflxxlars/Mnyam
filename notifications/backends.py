# Console e-mail backend that prints letters as readable text.
# The stock console backend prints the raw MIME message, and Ukrainian text
# comes out base64-encoded, so the letter cannot be read in the terminal.
from django.core.mail.backends.console import EmailBackend as ConsoleEmailBackend


class ReadableConsoleEmailBackend(ConsoleEmailBackend):
    def write_message(self, message):
        self.stream.write(f"Від: {message.from_email}\n")
        self.stream.write(f"Кому: {', '.join(message.to)}\n")
        self.stream.write(f"Тема: {message.subject}\n\n")
        self.stream.write(f"{message.body}\n")
        self.stream.write("-" * 79)
        self.stream.write("\n")
