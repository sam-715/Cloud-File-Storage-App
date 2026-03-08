# Cloud-File-Storage-App
A simple system where users can upload files that are stored in cloud storage.

# Project Goals:
- Have an S3 bucket.
- Be able to upload files from your web app.
- Files will be stored in the cloud.
- Users will be able to view previously uploaded files.

The goal is for the web app to be a bridge between users and cloud storage.

# Architecture:
```
User Browser
     ↓
Frontend Website
     ↓
Backend (Python server)
     ↓
AWS SDK
     ↓
S3 Bucket (cloud storage)
```
