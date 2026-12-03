from django.db import migrations

WHATSAPP_LINKS = {
    'wild-bunch': 'https://chat.whatsapp.com/JryAAgg2JOpAvKHRB3e3Bk?s=sw&p=a&iam=2',
    'black-panther': 'https://chat.whatsapp.com/DqSrGLl0LUb43V70ljG4uI?s=sw&p=a&iam=2',
    'storm-wolves': 'https://chat.whatsapp.com/CpqExKLsMxpLefD1LAsqhN?s=sw&p=a&iam=2',
    'the-rebels': 'https://chat.whatsapp.com/ErdceuvW2Fv7RewVFqzfxV?s=sw&p=a&iam=2',
}


def populate_whatsapp_links(apps, schema_editor):
    Clan = apps.get_model('clans', 'Clan')
    for slug, url in WHATSAPP_LINKS.items():
        Clan.objects.filter(slug=slug).update(whatsapp_link=url)


def clear_whatsapp_links(apps, schema_editor):
    Clan = apps.get_model('clans', 'Clan')
    Clan.objects.filter(slug__in=WHATSAPP_LINKS.keys()).update(whatsapp_link='')


class Migration(migrations.Migration):

    dependencies = [
        ('clans', '0002_clan_whatsapp_link'),
    ]

    operations = [
        migrations.RunPython(populate_whatsapp_links, clear_whatsapp_links),
    ]
