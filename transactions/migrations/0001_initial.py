# Initial simulated transaction schema.
import uuid
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    initial = True
    dependencies = [("wallets", "0001_initial")]
    operations = [
        migrations.CreateModel(
            name="Transaction",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("amount_paisa", models.PositiveBigIntegerField()),
                ("reference", models.CharField(max_length=40, unique=True)),
                ("description", models.CharField(blank=True, max_length=240)),
                ("status", models.CharField(choices=[("COMPLETED", "Completed"), ("PENDING", "Pending"), ("FLAGGED", "Flagged"), ("FAILED", "Failed")], default="COMPLETED", max_length=12)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("receiver_wallet", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="received_transactions", to="wallets.wallet")),
                ("sender_wallet", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="sent_transactions", to="wallets.wallet")),
            ],
            options={"ordering": ["-created_at"]},
        ),
    ]
