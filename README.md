# OFAC Portal (Django)

This is a Django portal demo:
- Application submissions
- Status lookup by Reference ID
- Support tickets
- Staff review in Django Admin
- Email notifications (printed to Shell by default)

## Run on Replit

### Extract the zip
If `unzip` is not available:

```bash
python -m zipfile -e ofac-portal-professional-fixed-v2.zip .
```

### Install dependencies

```bash
pip install -r requirements.txt
```

### Create DB + Admin user

```bash
python manage.py makemigrations
python manage.py migrate
python manage.py createsuperuser
```

### Run

```bash
python manage.py runserver 0.0.0.0:8000
```

Open:
- Site: `/`
- Admin: `/admin/`

## Email
By default, emails print in the Shell (console backend). To use SMTP, set environment variables and change `EMAIL_BACKEND` in `django_project/settings.py`.
