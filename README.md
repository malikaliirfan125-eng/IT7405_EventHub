# EventHub Bahrain (IT7405 individual project)

Event and ticket booking system: Bootstrap 5 + Django 3.2 + MongoDB (Djongo).
See `docs/IT7405_README.docx` for full run instructions.

Quick start (Python 3.9-3.11, MongoDB running on localhost:27017):

```
python -m venv venv && source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
python manage.py makemigrations booking
python manage.py migrate
python manage.py seed_demo            # demo data + admin / admin12345
python manage.py runserver
```
