# 🧠 Data Cleaning Assistant (MetaDoc+ Final)

> A powerful Streamlit-based data cleaning and transformation tool — built by **KAREEMBHAI** for analysts, learners, and data enthusiasts.  
> Upload any dataset, explore it visually, clean it interactively, and export refined data — all without writing a single line of code.
Accessible link : https://kareem-bhai-data-cleaning-assistant-ckicbcsxhkwzjz3qizznze.streamlit.app/

---

## 🌟 Overview

**Data Cleaning Assistant (MetaDoc+)** is a lightweight, open-source web app built with **Python, Pandas, and Streamlit**.  
It helps data analysts automate tedious preprocessing tasks — missing values, datatype corrections, outlier handling, text cleanup, filtering, sorting, grouping, and metadata documentation — all from an elegant browser interface.

The goal is to **save analysts’ time** and **simplify repetitive data preparation** before analysis or model building.

---

## 🚀 Key Features

### 🪶 Upload & Profiling
- Upload CSV or Excel files  
- Automatic datatype inference and anomaly detection  
- Missing-value heatmap and datatype distribution charts

### 🧹 Data Cleaning Assistant
- Fill missing values (mean, median, mode, custom, drop rows)  
- Detect and cap outliers (IQR-based)  
- Standardize text case and trim spaces  

### ⚙️ Quick Transformations
- Filter rows using intuitive conditions  
- Sort dataset ascending or descending  
- Group and aggregate (sum, mean, count, etc.)  
- Option to create new aggregated datasets  

### 📊 Quick EDA (Exploratory Data Analysis)
- Summary statistics (`describe()`)  
- Missing % bar plot  
- Correlation heatmap  
- Top categorical distributions

### 🧾 Metadata Management
- Auto-generated column metadata (detected & suggested datatypes)  
- Inline editable table for manual adjustments  
- Export metadata as JSON or Excel sheet

### 💾 Export Options
- Export cleaned dataset to Excel, CSV, or JSON  
- Excel exports include a **Metadata** sheet  
- Generates a `cleaning_report.txt` and `metadata.json`

### 🔄 Version Control
- Undo / Redo / Reset actions  
- Full action log for transparency  
- Merge multiple datasets with preview  

---

## 🧰 Tech Stack

| Component | Technology |
|------------|-------------|
| Frontend | Streamlit |
| Backend | Python |
| Data Handling | Pandas, NumPy |
| Visualization | Matplotlib |
| Export Engine | OpenPyXL, XlsxWriter |

---

## 🧪 Local Setup

Clone the repository and install dependencies:

```bash
git clone https://github.com/<your-username>/DataCleaningAssistant.git
cd DataCleaningAssistant
pip install -r requirements.txt
