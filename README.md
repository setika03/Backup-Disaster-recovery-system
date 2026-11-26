# Backup and Disaster Recovery Management System

## Project Overview

The **Backup and Disaster Recovery Management System** is a Python-based application developed using Streamlit and SQLite. It demonstrates how database backups can be created, monitored, verified, and restored after simulated data loss.

The main objective of this project is to demonstrate the importance of data protection, backup management, database integrity, and disaster recovery.

## Features

- **Database Dashboard:** Displays database records, backup count, database size, and latest backup status.
- **Record Management:** Allows users to add, edit, view, and delete database records.
- **Database Backup:** Creates backup copies of the SQLite database.
- **Backup Information:** Displays backup creation date, time, file size, and record count.
- **SHA-256 Checksum Verification:** Verifies backup file integrity using SHA-256 checksums.
- **Database Integrity Check:** Uses SQLite integrity checks to examine database consistency.
- **Simulated Data Loss:** Allows users to simulate data loss by deleting database records.
- **Database Restoration:** Restores database records from an available backup.
- **Recovery Time Measurement:** Measures the time taken to restore the database.
- **Backup Comparison:** Compares backup timestamps, file sizes, record counts, and checksums.
- **Resource Comparison Chart:** Displays backup-related resource comparisons.
- **Backup Download:** Allows users to download database backup files.
- **Backup Retention Policy:** Demonstrates backup retention and management.
- **Activity and Audit Logs:** Maintains records of important system activities and supports log exports in TXT and CSV formats.

## Technologies Used

| Technology | Purpose |
|---|---|
| Python | Application development |
| Streamlit | User interface |
| SQLite | Database management |
| Pandas | Data handling and comparison |
| SHA-256 | Backup integrity verification |
| GitHub | Source code management |


## Project Structure

```text
Backup-Disaster-recovery-system/
│
├── app.py
├── README.md
├── requirements.txt
├── .gitignore
│
├── backups/
│   └── Generated backup files
│
├── sample.db
└── activity.log
```

**Note:** The database, generated backup files, and activity logs are created locally when the application runs. These runtime files are excluded from the GitHub repository.


## Installation and Setup

### 1. Clone the Repository

```bash
git clone https://github.com/setika03/Backup-Disaster-recovery-system
```

### 2. Navigate to the Project Folder

```bash
cd Backup-Disaster-recovery-system
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Run the Application

```bash
python -m streamlit run app.py
```

The application will open in your default web browser.

## Demonstration Workflow

1. Open the database dashboard.
2. Add sample records to the database.
3. Create a database backup.
4. View backup details and verify the SHA-256 checksum.
5. Simulate data loss by deleting database records.
6. Restore the database using an available backup.
7. Check the restored records and recovery time.
8. Review backup comparisons, resource charts, and activity logs.

## Security and Data Integrity

The system demonstrates basic database protection and recovery mechanisms through:

- SHA-256 checksum generation and verification.
- SQLite database integrity checks.
- Backup management and retention.
- Activity logging for tracking system operations.
- Database restoration after simulated data loss.

SHA-256 verification helps detect changes to backup files when compared with their stored checksums. It does not provide encryption or guarantee backup authenticity.

## Cloud Computing Scope

This project focuses on implementing and demonstrating backup and disaster recovery functionality in a local environment.

Cloud deployment models, PaaS concepts, cloud component mapping, and estimated cloud costs are discussed separately as part of the project documentation. The current application does not perform actual cloud deployment.

## Team Members

- **Aman Yadav**
- **Setika Munjal**
- **Aditya Sharma**

## Conclusion

The Backup and Disaster Recovery Management System demonstrates the importance of maintaining reliable database backups and recovering information after unexpected data loss.

Through backup creation, checksum verification, simulated failures, database restoration, and audit logging, the project provides a practical demonstration of fundamental data protection and disaster recovery concepts.
