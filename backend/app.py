from flask import Flask, jsonify, request
from flask_cors import CORS
from flask_mysqldb import MySQL
import MySQLdb.cursors
import re
import boto3
from botocore.exceptions import ClientError
import uuid
from dotenv import load_dotenv

env = load_dotenv()

app = Flask(__name__)
CORS(app)
s3 = boto3.resource("s3")

def generate_presigned_view_url(bucket_name, object_key, expires_in=3600):
    try:
        return s3.generate_presigned_url(
            ClientMethod="get_object",
            Params={
                "Bucket": bucket_name,
                "Key": object_key
            },
            ExpiresIn=expires_in
        )
    except ClientError as e:
        print(f"Error generating view URL for {object_key}: {e}")
        return None

def generate_presigned_download_url(bucket_name, object_key, file_name, expires_in=3600):
    try:
        return s3.generate_presigned_url(
            ClientMethod="get_object",
            Params={
                "Bucket": bucket_name,
                "Key": object_key,
                "ResponseContentDisposition": f'attachment; filename="{file_name}"'
            },
            ExpiresIn=expires_in
        )
    except ClientError as e:
        print(f"Error generating download URL for {object_key}: {e}")
        return None

def get_file_type(filename):
    filename = filename.lower()
    if filename.endswith((".jpg", ".jpeg", ".png", ".gif", ".webp")):
        return "image"
    elif filename.endswith(".pdf"):
        return "pdf"
    elif filename.endswith((".mp4", ".mov", ".webm")):
        return "video"
    elif filename.endswith((".txt", ".csv")):
        return "text"
    else:
        return "other"

app.config["MYSQL_HOST"] = env.get("MYSQL_HOST")
app.config["MYSQL_USER"] = env.get("MYSQL_USER")
app.config["MYSQL_PASSWORD"] = env.get("MYSQL_PASSWORD")
app.config["MYSQL_DB"] = env.get("MYSQL_DB")

mysql = MySQL(app)

def create_table():
    cursor = mysql.connection.cursor()
    cursor.execute(
        "CREATE TABLE IF NOT EXISTS user (" \
        "userid INT NOT NULL PRIMARY KEY, " \
        "password VARCHAR(255) NOT NULL" \
        ")"
    )
    mysql.connection.commit()
    cursor.close()

with app.app_context():
    create_table()

@app.route("/password", methods=["GET", "POST"])
def store_password():
    message = ''
    if request.method == "POST" and 'password' in request.form:
        password = request.form.get("password")
        if not password:
            message = "Password is required."
            return jsonify({"status": "error", "code": 400, "message": message})
        cursor = mysql.connection.cursor()
        cursor.execute("SELECT * FROM user WHERE password = %s", (password,))
        existing_user = cursor.fetchone()
        cursor.close()
        if existing_user:
            message = "Welcome back! You can now upload your files."
            return jsonify({"status": "success", "code": 200, "message": message})
        else:
            if len(password) < 8:
                message = "Password must be at least 8 characters long."
                return jsonify({"status": "error", "code": 400, "message": message})
            elif len(password) > 20:
                message = "Password must be no more than 20 characters long."
                return jsonify({"status": "error", "code": 400, "message": message})
            elif not re.search(r"[A-Z]", password):
                message = "Password must contain at least one uppercase letter."
                return jsonify({"status": "error", "code": 400, "message": message})
            elif not re.search(r"[a-z]", password):
                message = "Password must contain at least one lowercase letter."
                return jsonify({"status": "error", "code": 400, "message": message})
            elif not re.search(r"\d", password):
                message = "Password must contain at least one digit."
                return jsonify({"status": "error", "code": 400, "message": message})
            elif not re.search(r"[!@#$%^&*(),.?\":{}|<>]", password):
                message = "Password must contain at least one special character."
                return jsonify({"status": "error", "code": 400, "message": message})
            else:
                userid = str(uuid.uuid4())
                cursor = mysql.connection.cursor()
                cursor.execute("INSERT INTO user (userid, password) VALUES (%s, %s)", (userid, password))
                mysql.connection.commit()
                cursor.close()
                message = "Password successfully created! You can now upload your files."
                return jsonify({"status": "success", "code": 201, "message": message, "userid": userid})


@app.get("/health")
def health_check():
    return jsonify({"status": "online", "service": "backend"})


@app.get("/api/files", methods=["GET", "POST"])
def list_files():
    if request.method == "POST":
        password = request.form.get("password")
        if not password:
            return jsonify({"status": "error", "code": 400, "message": "Password is required to list files."})
        cursor = mysql.connection.cursor()
        cursor.execute("SELECT userid FROM user WHERE password = %s", (password,))
        user = cursor.fetchone()
        cursor.close()
        if not user:
            return jsonify({"status": "error", "code": 400, "message": "Invalid password. Please try again."})
        userid = user[0]
        bucket_name = "aws-cfsa"
        bucket = s3.Bucket(bucket_name)

    files = []

    for obj in bucket.objects.filter(Prefix=f"{userid}/"):
        if obj.key.endswith("/"):
            continue

        file_name = obj.key.split("/")[-1]
        file_type = get_file_type(file_name)

        view_url = generate_presigned_view_url(bucket_name, obj.key)
        download_url = generate_presigned_download_url(bucket_name, obj.key, file_name)

        files.append({
            "name": file_name,
            "size": f"{obj.size / 1024:.2f} KB",
            "type": file_type,
            "view_url": view_url,
            "download_url": download_url
        })

    return jsonify({"status": "success", "files": files})


@app.post("/api/upload", methods=["GET", "POST"])
def upload_file():
    if request.method == "POST":
        if "file" not in request.files:
            return jsonify({"status": "error", "code": 400, "message": "No file part in the request."})
        file = request.files["file"]
        if file.filename == "":
            return jsonify({"status": "error", "code": 400, "message": "No file selected for uploading."})
        # S3 upload logic
        password = request.form.get("password")
        if not password:
            return jsonify({"status": "error", "code": 400, "message": "Password is required for uploading."})
        cursor = mysql.connection.cursor()
        cursor.execute("SELECT userid FROM user WHERE password = %s", (password,))
        user = cursor.fetchone()
        cursor.close()
        if not user:
            return jsonify({"status": "error", "code": 400, "message": "Invalid password. Please try again."})
        userid = user[0]
        files = request.files.getlist("file")
        for file in files:
            fullkey = f"{userid}/{file.filename}"
            s3.upload_fileobj(file, "aws-cfsa", fullkey, ExtraArgs={"ContentType": file.content_type})
        return jsonify({"status": "success", "code": 200, "message": "Upload successfull."})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)