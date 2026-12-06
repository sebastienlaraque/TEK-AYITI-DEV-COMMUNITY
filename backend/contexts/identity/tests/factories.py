import factory
from django.contrib.auth.hashers import make_password

from contexts.identity.infrastructure.models import User

PASSWORD = "Kokoye-Lanmè-2026!"


class UserFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = User

    email = factory.Sequence(lambda n: f"user{n}@example.com")
    full_name = factory.Faker("name", locale="fr_FR")
    role = "student"
    status = "active"
    password = factory.LazyFunction(lambda: make_password(PASSWORD))
