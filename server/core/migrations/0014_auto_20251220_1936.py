from django.db import migrations

def force_populate_embeddings(apps, schema_editor):
    # Historical migrations must not call a live external AI service.
    # Reindexing is handled explicitly by the durable analysis worker.
    pass

class Migration(migrations.Migration):
    dependencies = [
        ('core', '0013_researcher_embedding'),
    ]
    operations = [
        migrations.RunPython(force_populate_embeddings),
    ]
