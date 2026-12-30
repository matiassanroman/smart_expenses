# 💸 **Smart Expenses**

Automate your expense tracking effortlessly.  
**Smart Expenses** is a Python-based automation that reads expense-related emails and logs them into **Google Sheets** — running **manually or automatically** every day at **13:11 (Madrid time)** via **GitHub Actions**.

---

## 🧠 **Overview**

This project connects to your email account through **IMAP**, retrieves messages matching specific filters (sender, subject, date), parses and classifies them into spending categories, and records the results in **Google Sheets** using a Google Service Account.

It can run locally or automatically in the cloud, ensuring your expense log is always **up-to-date and accurate**.

---

## ⚙️ **Technologies Used**

- 🐍 **Python 3.13**
- 🧾 **Google Sheets API**
- 📬 **IMAP / Gmail**
- ⚡ **python-dotenv**
- 🤖 **GitHub Actions** for automation
- 🧱 **Logging** for structured runtime monitoring

---

## 🧩 **Project Structure**

```bash
smart_expenses/
├── app.py                 # Main entry point
├── utils/
│   ├── retrieve_emails.py # Fetch and parse emails via IMAP
│   ├── parser.py          # Extract expense data from email content
│   ├── classifier.py      # Categorize expenses using predefined rules
│   ├── sheets.py          # Append parsed data into Google Sheets
│   └── connection.py      # Handles IMAP connection and errors
├── config/
│   ├── settings.py        # Loads environment variables and constants
│   ├── constants.py       # Shared constant values
│   └── categories.json    # Generic categories for classification
├── tests/
│   └── test_parser.py     # Parser tests with made-up data
├── secrets/
│   └── key.json           # Google service account key (ignored by Git)
├── .github/
│   └── workflows/
│       └── daily-run.yml      # GitHub Actions workflow (runs daily)
└── requirements.txt
```

---

## 🚀 **Local Setup**

### 1️⃣ Clone the repository

```bash
git clone https://github.com/matiassanroman/smart_expenses.git
cd smart_expenses
```

### 2️⃣ Create a virtual environment

```bash
python -m venv env
# macOS / Linux
source env/bin/activate
# Windows
env\Scripts\activate
```

### 3️⃣ Install dependencies

```bash
pip install -r requirements.txt
```

### 4️⃣ Configure environment variables

Create a file named `.env.local` in the project root:

```env
IMAP_SERVER=imap.gmail.com
EMAIL_USER=your_email@gmail.com
EMAIL_PASS=your_app_password
SEARCH_FROM="no-reply@somewhere.com"
SEARCH_SUBJECT="Your Expense Receipt"
SEARCH_SUBJECT_2="Your Card Hold"
SPREADSHEET_ID=your_google_sheet_id
SERVICE_ACCOUNT_KEY_PATH=secrets/key.json
```

💡 *For Gmail, you must enable [App Passwords](https://myaccount.google.com/apppasswords) to connect via IMAP securely.*

### 5️⃣ Add your Google service account key

1. Create a service account in your [Google Cloud Console](https://console.cloud.google.com/).  
2. Enable the **Google Sheets API**.  
3. Download the JSON key file and save it as `secrets/key.json`.  
4. Share your Google Sheet with the service account email (`xxxx@xxxx.iam.gserviceaccount.com`).

### 6️⃣ Personal categories (optional)

Copy `config/categories.json` to `config/categories.local.json` and add your own merchants. This file is used instead of the generic one and is ignored by Git.

---

## 🧪 **Run Locally**

There are two ways to run it:

**1. Previous day** (default, the one used by GitHub Actions)

```bash
python app.py
```

**2. Date range** (dates in `DD/MM/YYYY` format, both days included)

```bash
# From one day to another
python app.py --desde 01/03/2026 --hasta 31/03/2026

# A single day
python app.py --desde 15/03/2026 --hasta 15/03/2026

# From one day until yesterday
python app.py --desde 15/03/2026
```

⚠️ *Duplicates are not checked: running the same days again adds their expenses to the sheet again.*

Both will:

1. Connect to your Gmail account and search all your mail, including archived and labelled emails (not Trash or Spam)  
2. Retrieve the expense emails of the selected days  
3. Classify and parse them  
4. Append the data into your Google Sheet  

---

## 🤖 **Automate with GitHub Actions**

The included workflow `.github/workflows/daily-run.yml` runs automatically every day at **13:11 (Madrid time)**.

### ✅ How it works

1. GitHub Actions checks out your repository  
2. Installs Python and dependencies  
3. Securely reconstructs `.env.local` and `secrets/key.json` from GitHub Secrets  
4. Runs `app.py`  
5. Sends an email with the number of expenses and the total, or a failure notice  

---

## 🔐 **Required GitHub Secrets**

| Secret name           | Description                             |
| --------------------- | --------------------------------------- |
| `IMAP_SERVER`         | IMAP server (e.g., `imap.gmail.com`)    |
| `EMAIL_USER`          | Your Gmail address                      |
| `EMAIL_PASS`          | Your Gmail App Password                 |
| `SEARCH_FROM`         | Sender filter for expenses              |
| `SEARCH_SUBJECT`      | Subject filter for expenses             |
| `SEARCH_SUBJECT_2`    | Second subject filter (card holds)      |
| `SPREADSHEET_ID`      | Your Google Sheet ID                    |
| `SERVICE_ACCOUNT_KEY` | JSON string of your service account key |
| `CATEGORIES_JSON`     | Optional: your own `categories.json`    |

---

## 🧹 **Security Notes**

- `.env.local` and `secrets/key.json` are **dynamically generated** during the workflow and **never committed** to Git.  
- All sensitive data is stored in **GitHub Secrets**.  
- The logs only show **how many** expenses were saved, never merchants or amounts.  
- The workflow automatically **removes temporary credentials** after each run.

---

## **Update Version**
- 1.0.0
