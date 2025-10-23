cat > web.py << 'EOF'
from fastapi import FastAPI, Request, Response
from fastapi.responses import HTMLResponse
import csv
import os
from decouple import config

app = FastAPI()
CSV_FILE = "zayavki.csv"
ADMIN_ID = config("ADMIN_ID", cast=int)
BOT_USERNAME = config("BOT_USERNAME")

@app.get("/ankets", response_class=HTMLResponse)
async def show_ankets():
    if not os.path.exists(CSV_FILE):
        return "<h2>Заявок пока нет</h2>"
    html = """
    <html><head><title>Заявки на ремонт</title></head><body>
    <h2>Список заявок</h2>
     <table border='1' style='border-collapse: collapse;'>
    """
    with open(CSV_FILE, encoding='utf-8') as f:
        reader = csv.reader(f)
        headers = next(reader)
        html += "<tr>" + "".join(f"<th>{h}</th>" for h in headers) + "</tr>"
        for row in reader:
            html += "<tr>" + "".join(f"<td>{cell}</td>" for cell in row) + "</tr>"
    html += "</table></body></html>"
    return html

LOGIN_PAGE = f"""
<!DOCTYPE html>
<html>
<head><title>Админ-панель</title></head>
<body>
<h2>🔐 Войдите через Telegram</h2>
<script async src="https://telegram.org/js/telegram-widget.js?22"
  data-telegram-login="{BOT_USERNAME}"
  data-size="large"
  data-auth-url="/admin/auth"
   data-request-access="write"></script>
</body>
</html>
"""

@app.get("/admin", response_class=HTMLResponse)
async def admin_login():
    return LOGIN_PAGE

@app.get("/admin/auth")
async def auth_handler(request: Request):
    user_id = request.query_params.get("id")
    if not user_id or int(user_id) != ADMIN_ID:
        return Response(content="🚫 Доступ запрещён", status_code=403)
    return await show_ankets()
EOFS