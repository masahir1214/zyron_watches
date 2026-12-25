# Chalane ka tareeqa

    pip install -r requirements.txt
    python app.py

Phir http://127.0.0.1:5000 kholein. Orders orders.db mein save hote hain.
Live par SECRET_KEY env variable set karein.

## Admin panel

ADMIN_PASSWORD aur SECRET_KEY set karke app chalayein, phir /admin kholein.

    Windows PowerShell:  $env:ADMIN_PASSWORD="apna-password"; python app.py
    Linux/Mac:           ADMIN_PASSWORD="apna-password" python app.py

Local par env ki jagah ADMIN_PASSWORD.txt (sirf password likhein) bhi rakh sakte hain. Ise commit na karein.
