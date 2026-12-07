from flask_wtf import FlaskForm
from wtforms import PasswordField, StringField, SubmitField
from wtforms.validators import (
    EqualTo, Email, InputRequired, Length, ValidationError,
)

from models import User


class RegisterForm(FlaskForm):
    email = StringField(
        "Email",
        validators=[
            InputRequired(message="Enter your email address."),
            Email(message="Enter a valid email address."),
            Length(max=120, message="Email must be 120 characters or fewer."),
        ],
    )
    password = PasswordField(
        "Password",
        validators=[
            InputRequired(message="Choose a password."),
            Length(min=8, max=128, message="Password must be 8 to 128 characters."),
        ],
    )
    confirm = PasswordField(
        "Confirm password",
        validators=[
            InputRequired(message="Re-enter your password."),
            EqualTo("password", message="The two passwords do not match."),
        ],
    )
    submit = SubmitField("Create account")

    def validate_email(self, field):
        email = (field.data or "").strip().lower()
        if User.query.filter_by(email=email).first():
            raise ValidationError("That email is already registered. Sign in instead.")


class LoginForm(FlaskForm):
    email = StringField(
        "Email",
        validators=[
            InputRequired(message="Enter your email address."),
            Email(message="Enter a valid email address."),
        ],
    )
    password = PasswordField(
        "Password", validators=[InputRequired(message="Enter your password.")]
    )
    submit = SubmitField("Sign in")
