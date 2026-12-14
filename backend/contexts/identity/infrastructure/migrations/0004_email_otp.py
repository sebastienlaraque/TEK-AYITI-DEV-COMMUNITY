"""Codes OTP par e-mail.

`email_verified_at` reçoit « maintenant » pour tous les comptes existants : personne n'est bloqué par la
nouvelle vérification, seules les inscriptions faites après ce déploiement doivent saisir un code.
"""

import django.db.models.deletion
import django.utils.timezone
import uuid
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('identity', '0003_soft_delete_and_requests'),
    ]

    operations = [
        migrations.AddField(
            model_name='user',
            name='email_verified_at',
            field=models.DateTimeField(blank=True, default=django.utils.timezone.now, null=True),
        ),
        migrations.CreateModel(
            name='EmailOtp',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('purpose', models.CharField(choices=[('verify_email', "Vérification de l'adresse"), ('password_reset', 'Mot de passe oublié')], max_length=20)),
                ('code_hash', models.CharField(max_length=128)),
                ('attempts', models.PositiveSmallIntegerField(default=0)),
                ('created_at', models.DateTimeField()),
                ('expires_at', models.DateTimeField()),
                ('user', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='email_otps', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'db_table': 'identity_email_otp',
                'constraints': [models.UniqueConstraint(fields=('user', 'purpose'), name='identity_email_otp_one_per_purpose'), models.CheckConstraint(condition=models.Q(('purpose__in', ['verify_email', 'password_reset'])), name='identity_email_otp_purpose_valid')],
            },
        ),
    ]
