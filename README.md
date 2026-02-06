# FTC OPR & Advancement Dashboard

> **Proudly developed by [FTC Team 16008](https://www.ftc16008.org)** 🚀

A Flask-based scouting application for the **FIRST Tech Challenge (FTC)**. This tool fetches real-time match data from the official FIRST API to calculate **Offensive Power Ratings (OPR)**, track **Advancement Points**, and manage **Scouting Notes**.

## 🚀 Features

*   **Component OPR Analysis**: Uses linear algebra (NumPy) to calculate:
    *   Overall OPR
    *   Auto & Teleop OPR
    *   Specific scoring metrics: Ascent, Pattern, and Artifact Counts
    *   Ranking Point (RP) contribution estimates
*   **Advancement Calculator**: Automatically computes advancement points based on the official game manual criteria:
    *   Qualification Rank Points
    *   Alliance Selection Points (Captain/Pick)
    *   Playoff Performance (Winner/Finalist)
    *   Judged Awards (Inspire, Think, Connect, etc.)
*   **Scouting Database**: Local JSON storage for team-specific notes.
*   **Offline Caching**: Caches API responses in the `data/` directory to reduce API usage and speed up loading.

## 📋 Prerequisites

*   Python 3.8+
*   An active account and API Key from [ftc-api.firstinspires.org](https://ftc-api.firstinspires.org).

## 🛠️ Installation

1.  **Clone the repository**
    ```bash
    git clone https://github.com/yourusername/ftc-scouting-app.git
    cd ftc-scouting-app
    ```

2.  **Set up a Virtual Environment (Optional)**
    ```bash
    # Windows
    python -m venv venv
    venv\Scripts\activate

    # Mac/Linux
    python3 -m venv venv
    source venv/bin/activate
    ```

3.  **Install Dependencies**
    ```bash
    pip install flask requests numpy
    ```

## ⚙️ Configuration

Since sensitive credentials are **ignored** by Git, you must create a configuration file locally.

1.  Create a file named `config.py` in the root directory.
2.  Add your FTC API credentials and the current season year:

```python
# config.py
USERNAME = "your_email_address"
PASSWORD = "your_api_key_guid"
SEASON_YEAR = "2025"
Note: The data/ folder and config.py are included in .gitignore to keep your API keys and cached data secure.
💻 Usage
Start the Server
code
Bash
python app.py
Open the Dashboard
Navigate to http://127.0.0.1:5000/ in your browser.
View an Event
Enter an event code (e.g., USMICMP, FOC, USMIMIT) on the home screen.
Stats View: See calculated OPRs and add notes for specific teams.
Advancement View: Click the "Advancement" link to see the predicted advancement order based on the current data.
Refresh: Use the refresh button to clear the local cache and pull the latest scores from the API.
📂 Project Structure
code
Text
.
├── app.py              # Main Flask application & advancement logic
├── ftc_stats.py        # API handling & OPR mathematics
├── config.py           # (Local only) API Credentials
├── data/               # (Local only) Cached JSON data
├── templates/          # HTML Templates
│   ├── home.html
│   ├── event.html
│   └── advancement.html
└── .gitignore          # Git configuration
🤖 About Team 16008
This project is maintained by FTC Team 16008. We are dedicated to creating open-source tools to help the FIRST community analyze data and strategize effectively.

🌐 Visit our website: www.ftc16008.org

🐞 Troubleshooting
OPR values are 0 or empty: OPR requires a system of linear equations to be solvable. If the event hasn't started or very few matches have been played, the math may not converge yet.
"No stats data found": Ensure the Event Code is correct and the event is valid for the SEASON_YEAR defined in config.py.
401 Unauthorized: Double-check your username and API key in config.py.
📜 License
Distributed under the MIT License.