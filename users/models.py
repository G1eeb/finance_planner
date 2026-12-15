from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    id = models.AutoField(primary_key=True)
    name = models.CharField("Имя для отображения", max_length=150, blank=True)
    REQUIRED_FIELDS = ["email", "name"]

    class Meta:
        db_table = "auth_user"
        swappable = "AUTH_USER_MODEL"
        verbose_name = "Пользователь"
        verbose_name_plural = "Пользователи"

    @property
    def display_name(self):
        return self.name or self.get_username()
