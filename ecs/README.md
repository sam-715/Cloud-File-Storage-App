# ECS Deployment Guide

This folder contains starter templates for deploying Cloud File Storage App on Amazon ECS Fargate.

## Files

- `backend-task-definition.json`: ECS task definition for Flask backend
- `frontend-task-definition.json`: ECS task definition for static frontend container
- `backend-task-role-policy.json`: IAM policy for backend task role (Secrets Manager + S3)

## Prerequisites

- ECR repositories for backend and frontend images
- ECS cluster
- IAM roles:
  - `ecsTaskExecutionRole` (standard ECS execution permissions)
  - backend task role with policy from `backend-task-role-policy.json`
- Secrets Manager secret(s) for MySQL settings

## 1) Build and push images

Update image names/tags in each task definition after pushing to ECR.

## 2) Update placeholders

Replace placeholders in JSON files:

- `<account-id>`
- `<region>`
- `<your-frontend-domain>`

## 3) Create backend task role policy

Attach `backend-task-role-policy.json` to your backend task role.

## 4) Register task definitions

```bash
aws ecs register-task-definition --cli-input-json file://ecs/backend-task-definition.json
aws ecs register-task-definition --cli-input-json file://ecs/frontend-task-definition.json
```

## 5) Create ECS services

Create one service per task definition in your ECS cluster, then attach each service to an ALB target group.

## 6) ALB routing

Recommended:

- `https://app.example.com/` -> frontend target group
- `https://app.example.com/api/*` -> backend target group
- `https://app.example.com/password*` and `https://app.example.com/logout` -> backend target group
- `https://app.example.com/health` -> backend target group

## Runtime settings to verify

Backend environment variables:

- `AWS_REGION`
- `AWS_APP_CONFIG_SECRET_NAME`
- `CORS_ALLOWED_ORIGINS`
- `SESSION_COOKIE_SECURE=true`
- `SESSION_COOKIE_SAMESITE=None`
- `FLASK_DEBUG=false`

## Notes

- Do not pass static AWS keys to containers on ECS. Use task roles.
- Use RDS/Aurora for production database instead of running MySQL in ECS for this app.

## One-Time Learning Deployment (No Production Setup)

If you just want ECS practice and plan to delete everything after, use this simplified approach:

1. Create a small temporary RDS MySQL instance (Free Tier eligible if available in your account/region).
2. Put its connection values in the `cfsa/dev` Secrets Manager secret.
3. Use the ALB DNS name (no custom domain required).
4. In backend environment, use:
  - `CORS_ALLOWED_ORIGINS=http://<your-alb-dns-name>`
  - `SESSION_COOKIE_SECURE=false`
  - `SESSION_COOKIE_SAMESITE=Lax`
  - `FLASK_DEBUG=false`
5. Deploy, test, and then delete ECS services, ALB, task definitions, log groups, and the RDS instance.

Why this path:

- It is much simpler than hosting MySQL inside ECS.
- You still practice the important ECS concepts: ECR, task definitions, services, ALB routing, IAM task roles, and Secrets Manager.
