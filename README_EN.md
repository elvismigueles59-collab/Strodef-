[*Leer en Español*](README.md)

# NATALY Vision SDK 🚁

**Autonomous computer vision system for search and rescue (SAR) drones.**

NATALY is a Software Development Kit (SDK) designed to empower low-cost drones with artificial intelligence. It uses lightweight models (YOLOv8 TFLite) to detect people in real-time, without the need for an internet connection, processing everything onboard (Edge Computing).

## 📊 Performance and Stress Tests (Benchmark)

The SDK has been validated in Linux environments (2 vCPUs, 1 GB RAM, equivalent to a Raspberry Pi 4) with the following results:

| Operation Mode | Time per frame | Speed (FPS) | Recommended Use |
| :--- | :--- | :--- | :--- |
| **Normal (Fast)** | 65.8 ms | **15.2 FPS** | Standard patrol at low altitude (fluid detection). |
| **Long Distance (Slicing)** | 273.2 ms | **3.7 FPS** | Stationary flight (HOLD), search above 12 meters. |

## 🚀 Key Features

* **Single-command startup:** Launches vision, flight control, and dashboard simultaneously.
* **Altitude Logic:** Detects target size and commands descent or hold automatically.
* **MAVLink Communication:** Sends real commands to Pixhawk autopilots.
* **Integrated Dashboard:** Web interface with telemetry (battery, altitude, heading) and HUD on video.
* **100% Offline:** Operates without internet at the edge (Edge Computing).

## 🐳 Docker Installation (Recommended)

If you don't want to worry about manual dependency installation, use Docker.

Step 1: Build the image (don't forget the dot at the end).

    docker build -t nataly-vision .

Step 2: Run the container.

    docker run -it --device=/dev/video0 nataly-vision

## 💻 Manual Installation (Termux / Linux)

If you prefer to run it directly on your system:

Step 1: Clone the repository.

    git clone https://github.com/elvismigueles59-collab/Strodef-.git
    cd Strodef-

Step 2: Install system dependencies (Termux only).

    pkg install python python-pip opencv-python python-numpy termux-api libxml2 libxslt -y

Step 3: Install Python libraries.

    pip install -r requirements.txt
    pip install pymavlink==2.4.43

Step 4: Run the system.

    python main.py

## 📬 Contact & Collaboration

Do you have questions, suggestions, or want to collaborate on the project? 

You can contact me directly via email:

* **Email:** elvismigueles59@gmail.com
