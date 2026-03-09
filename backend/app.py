from flask import Flask, jsonify, request
from flask_cors import CORS
import boto3
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
CORS(app)
s3 = boto3.resource("s3")

for bucket in s3.buckets.all():
    print(bucket.name)

@app.route("/password", methods=["POST"])
# To do


@app.get("/health")
def health_check():
    return jsonify({"status": "ok", "service": "backend"})


@app.get("/api/files")
def list_files():
    # Placeholder response. Replace with S3 list logic later.
    sample_files = [
        {"name": "example-report.pdf", "size": "245 KB"},
        {"name": "profile-photo.png", "size": "1.2 MB"},
    ]
    return jsonify(sample_files)


@app.post("/api/upload")
def upload_file():
    # Placeholder endpoint. Later this will upload to S3.
    uploaded = request.files.get("file")
    if not uploaded:
        return jsonify({"error": "No file was provided"}), 400

    return jsonify(
        {
            "message": "Upload endpoint is ready. S3 integration comes next.",
            "filename": uploaded.filename,
        }
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
