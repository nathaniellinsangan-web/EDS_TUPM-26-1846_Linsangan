# EDS_TUPM-26-1846_Linsangan

**Topic ID:** AIM-03 (Thermal Overload Prediction) — Computer Programming 1 Final Project, TUP Manila.

## Dataset
Electric Motor Temperature (Kaggle, wkirgsn; Paderborn University): https://www.kaggle.com/datasets/wkirgsn/electric-motor-temperature
License: *(copy from the dataset page)*
Variables: u_q, u_d, i_d, i_q, motor_speed, torque, coolant, ambient, pm, stator_winding, stator_tooth, stator_yoke, profile_id
Unique filter: *(to be filled after instructor approval)*

## Retained from Lab Activity 10
Flask structure, `User` model, validated Flask-WTF forms, password hashing, Flask-Login, shared `base.html` layout.

## New in the final project
Animated sign in / sign up / sign out pages, protected research dashboard and dataset view, protected output downloads, POST + CSRF logout, error pages, `analysis/` package (next stage).

## Setup
```powershell
py -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```
Download `measures_v2.csv` from the dataset page and place it in `data/raw/` (the file is too large for GitHub and is git-ignored).
Copy your logo to `static/images/TUP.png` (optional).

## Secret key and database
The secret key is never stored in source. Set the `SECRET_KEY` environment variable (see `.env.example`), or let the app generate `instance/secret.key` on first run. The empty account database (`instance/app.db`) is created automatically on first launch.

## Run
```powershell
py app.py
```
Open http://127.0.0.1:5000/, choose **Sign up** to create an account, then **Sign in**.

## Regenerating results
Click **Run analysis** on the dashboard. *(pipeline added in the next stage)*

## Known limitations
No overload labels in the dataset; high-temperature observations are statistical flags, not confirmed faults.
