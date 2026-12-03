
from django.db import models
from django.contrib.auth.models import BaseUserManager, AbstractUser


class Team(models.Model):
    id = models.BigAutoField(primary_key=True)
    name = models.CharField(max_length=200, null=True, blank=True)

    def __str__(self):
        return self.name or ""


class CustomUserManager(BaseUserManager):
    def create_user(self, email, password=None, **kwargs):
        if not email:
            raise ValueError("Email required")
        if not password:
            raise ValueError("Password required")

        email = self.normalize_email(email)
        user = self.model(email=email, **kwargs)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **kwargs):
        kwargs.setdefault("is_staff", True)
        kwargs.setdefault("is_superuser", True)
        kwargs.setdefault("is_active", True)

        if kwargs.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True")
        if kwargs.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True")

        return self.create_user(email, password, **kwargs)


class User(AbstractUser):
    class UserRole(models.TextChoices):
        admin = "ADMIN", "ADMIN"
        manager = "MANAGER", "MANAGER"
        agent = "AGENT", "AGENT"

    email = models.EmailField(max_length=200, unique=True)
    name = models.CharField(max_length=200, blank=True, null=True)
    role = models.CharField(
        max_length=200,
        default=UserRole.agent,
        choices=UserRole.choices
    )
    team = models.ForeignKey(
        Team,
        on_delete=models.SET_NULL,
        related_name="users",
        null=True,
        blank=True
    )
    specialization = models.TextField(blank=True, null=True)
    skills = models.JSONField(default=list)
    reference = models.CharField(max_length=10, null=True, blank=True)
    token_verified = models.BooleanField(default=False)
    token_version = models.PositiveIntegerField(default=0)
    created_at = models.DateField(auto_now_add=True)

    username = None
    first_name = None
    last_name = None

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    objects = CustomUserManager()

    def save(self, *args, **kwargs):
        is_new = self.pk is None
        super().save(*args, **kwargs)

        if is_new or not self.reference:
            prefix_map = {
                self.UserRole.admin: "AD",
                self.UserRole.manager: "MA",
                self.UserRole.agent: "AG",
            }
            prefix = prefix_map.get(self.role, "AG")
            self.reference = f"{prefix}-{self.pk}"
            type(self).objects.filter(pk=self.pk).update(
                reference=self.reference
            )

    def __str__(self):
        return self.email if not self.name else self.name
