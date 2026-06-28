# Nigah Cloud: Future Production Architecture Roadmap

This document outlines the architectural plan to scale **Nigah** from a local Python beta system into a mass-market, cloud-hosted, mobile-first open-source security application.

---

## 📱 The Problem we are Solving
* **Beta Version**: Runs locally on a laptop, requiring Python, libraries, and high CPU/GPU power.
* **Production Vision**: Users download a mobile app (iOS/Android), connect their existing home security/IP cameras, and get AI security alerts without needing a laptop or a home server.

---

## 🛠️ The Future 3-Tier Architecture

To make the system work without a local laptop, we split Nigah into three layers:

```
[ IP Cameras / Webcams ]  --> Streams to -->  [ Nigah Cloud AI Engine ]
                                                       | (Processes Analytics)
                                                       v
[ User's Phone (Mobile App) ] <-- Receives <-- [ Push Alerts & Database Logs ]
```

### 1. The Client Layer (Home Cameras)
Home cameras connect to the cloud using one of two methods:
* **Direct Cloud Connect**: Modern IP cameras (supporting RTSP/ONVIF) connect to the home router. The Nigah mobile app scans the local network, identifies the cameras, and establishes a secure peer-to-peer connection (WebRTC) to bridge the camera stream directly to the Nigah Cloud.
* **Hardware Bridge (Optional)**: A micro-bridge (running on a cheap device like an ESP32-CAM or Raspberry Pi Zero) plugs into the user's home router. It gathers feed streams and forwards them securely to the cloud.

### 2. The Cloud Layer (The Brain)
Instead of processing AI on the user's computer, we host the AI models on a scalable cloud server (e.g., AWS, GCP, or a GPU-container runner like RunPod/Replicate):
* **Object & Face Detection (YOLO / Face Recognition)**: Runs in lightweight, serverless cloud containers with GPU acceleration.
* **Serverless Cost Optimization**: To keep cloud hosting costs extremely low, the cameras only stream video frames to the cloud *when motion is detected* by the camera's built-in local sensor (eliminating 24/7 video uploading bandwidth and cost).
* **Secure Cloud Storage**: Intruder snapshots are uploaded to an encrypted cloud storage bucket (like AWS S3 or Supabase Storage).

### 3. The App Layer (User Interface)
The mobile app (built with Flutter or React Native) serves as the primary controller:
* **Account Setup**: Users register an account, set their preferences, and scan their face directly through their phone camera. The face vector is generated and stored securely in a cloud database (like Supabase / PostgreSQL).
* **Push Notifications**: If the Cloud AI detects an intruder or unknown face, it sends a Firebase Push Notification directly to the user's phone within 2 seconds, displaying the intruder's photo and age.
* **Remote Control Dashboard**: Monitor status, check logs, view captured images, and toggle system arm/disarm states.

---

## 🚀 Open-Source Monetization & Deployment Model
To ensure this remains free and accessible:
1. **Self-Hosted Community Version**: Developers can download the source code, launch the Docker containers on their own cloud accounts (like AWS or digital ocean), and run it completely free.
2. **Nigah Managed Cloud (SaaS)**: A paid, low-cost subscription managed by you, where everyday non-technical users pay a small monthly fee to use your hosted Nigah cloud servers without needing to set up anything themselves.
