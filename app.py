
import streamlit as st
import sqlite3
import shutil
import hashlib
import json
import os
import time
import io
import pandas as pd

from pathlib import Path
from datetime import datetime

# =====================================================
# CONFIGURATION
# =====================================================

st.set_page_config(
    page_title="Backup & Recovery Manager",
    page_icon="🗄️",
    layout="wide"
)

DB_PATH = Path("sample.db")
BACKUP_DIR = Path("backups")
LOG_PATH = Path("activity.log")

BACKUP_DIR.mkdir(exist_ok=True)

# =====================================================
# DATABASE INITIALIZATION
# =====================================================

def connect_db():
    return sqlite3.connect(str(DB_PATH))


def initialize_database():
    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            content TEXT NOT NULL,
            created_at TEXT,
            updated_at TEXT
        )
    """)

    cursor.execute("PRAGMA table_info(notes)")
    columns = [column[1] for column in cursor.fetchall()]

    if "created_at" not in columns:
        cursor.execute(
            "ALTER TABLE notes ADD COLUMN created_at TEXT"
        )

    if "updated_at" not in columns:
        cursor.execute(
            "ALTER TABLE notes ADD COLUMN updated_at TEXT"
        )

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    cursor.execute("""
        UPDATE notes
        SET created_at = ?
        WHERE created_at IS NULL
    """, (now,))

    cursor.execute("""
        UPDATE notes
        SET updated_at = created_at
        WHERE updated_at IS NULL
    """)

    conn.commit()
    conn.close()


initialize_database()

# =====================================================
# ACTIVITY LOGGING
# =====================================================

def log_event(message):
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    with open(LOG_PATH, "a", encoding="utf-8") as file:
        file.write(f"[{timestamp}] {message}\n")


def read_logs():
    if not LOG_PATH.exists():
        return []

    with open(LOG_PATH, "r", encoding="utf-8") as file:
        return file.readlines()


# =====================================================
# DATABASE OPERATIONS
# =====================================================

def get_records():
    conn = connect_db()

    df = pd.read_sql_query(
        "SELECT * FROM notes ORDER BY id DESC",
        conn
    )

    conn.close()
    return df


def get_record_count():
    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("SELECT COUNT(*) FROM notes")
    count = cursor.fetchone()[0]

    conn.close()
    return count


def add_record(title, content):
    conn = connect_db()
    cursor = conn.cursor()

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    cursor.execute("""
        INSERT INTO notes
        (title, content, created_at, updated_at)
        VALUES (?, ?, ?, ?)
    """, (title, content, now, now))

    conn.commit()
    conn.close()

    log_event(f"Record added: {title}")


def update_record(record_id, title, content):
    conn = connect_db()
    cursor = conn.cursor()

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    cursor.execute("""
        UPDATE notes
        SET title = ?, content = ?, updated_at = ?
        WHERE id = ?
    """, (title, content, now, record_id))

    conn.commit()
    conn.close()

    log_event(f"Record updated: ID {record_id}")


def delete_record(record_id):
    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute(
        "DELETE FROM notes WHERE id = ?",
        (record_id,)
    )

    conn.commit()
    conn.close()

    log_event(f"Record deleted: ID {record_id}")


# =====================================================
# CHECKSUM AND DATABASE INTEGRITY
# =====================================================

def calculate_checksum(file_path):
    sha256 = hashlib.sha256()

    with open(file_path, "rb") as file:
        for chunk in iter(lambda: file.read(4096), b""):
            sha256.update(chunk)

    return sha256.hexdigest()


def check_database(file_path):
    try:
        conn = sqlite3.connect(str(file_path))
        cursor = conn.cursor()

        cursor.execute("PRAGMA integrity_check")
        result = cursor.fetchone()[0]

        conn.close()
        return result

    except sqlite3.Error as error:
        return f"Error: {error}"


# =====================================================
# BACKUP METADATA
# =====================================================

def get_metadata(backup_path):
    metadata_path = Path(str(backup_path) + ".json")

    # Rebuild missing metadata for an existing readable backup
    if not metadata_path.exists():
        try:
            checksum = calculate_checksum(backup_path)

            conn = sqlite3.connect(str(backup_path))
            cursor = conn.cursor()

            cursor.execute("PRAGMA integrity_check")
            integrity = cursor.fetchone()[0]

            if integrity != "ok":
                conn.close()
                return {}

            cursor.execute("SELECT COUNT(*) FROM notes")
            record_count = cursor.fetchone()[0]

            conn.close()

            metadata = {
                "filename": backup_path.name,
                "created_at": datetime.fromtimestamp(
                    backup_path.stat().st_mtime
                ).strftime("%Y-%m-%d %H:%M:%S"),
                "file_size": round(
                    backup_path.stat().st_size / 1024, 2
                ),
                "sha256": checksum,
                "record_count": record_count
            }

            with open(
                metadata_path,
                "w",
                encoding="utf-8"
            ) as file:
                json.dump(metadata, file, indent=4)

            log_event(
                f"Missing metadata rebuilt: {backup_path.name}"
            )

            return metadata

        except Exception:
            return {}

    try:
        with open(metadata_path, "r", encoding="utf-8") as file:
            metadata = json.load(file)

        required_fields = [
            "filename",
            "created_at",
            "file_size",
            "sha256",
            "record_count"
        ]

        if not all(field in metadata for field in required_fields):
            return {}

        return metadata

    except (json.JSONDecodeError, OSError):
        return {}


# =====================================================
# BACKUP MANAGEMENT
# =====================================================

def list_backups():
    return sorted(
        BACKUP_DIR.glob("*.db"),
        key=lambda path: path.stat().st_mtime,
        reverse=True
    )


def create_backup():
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")

    backup_path = BACKUP_DIR / f"backup_{timestamp}.db"

    source = connect_db()
    destination = sqlite3.connect(str(backup_path))

    try:
        source.backup(destination)
    finally:
        destination.close()
        source.close()

    integrity = check_database(backup_path)

    if integrity != "ok":
        backup_path.unlink(missing_ok=True)
        raise RuntimeError(
            f"New backup failed integrity check: {integrity}"
        )

    checksum = calculate_checksum(backup_path)

    metadata = {
        "filename": backup_path.name,
        "created_at": datetime.now().strftime(
            "%Y-%m-%d %H:%M:%S"
        ),
        "file_size": round(
            backup_path.stat().st_size / 1024, 2
        ),
        "sha256": checksum,
        "record_count": get_record_count()
    }

    metadata_path = Path(str(backup_path) + ".json")

    with open(
        metadata_path,
        "w",
        encoding="utf-8"
    ) as file:
        json.dump(metadata, file, indent=4)

    log_event(f"Backup created: {backup_path.name}")

    return backup_path


def verify_backup(backup_path):
    metadata = get_metadata(backup_path)

    if not metadata:
        return False, "Backup metadata missing or invalid."

    expected_checksum = metadata.get("sha256")

    if not expected_checksum:
        return False, "Backup checksum is missing."

    try:
        actual_checksum = calculate_checksum(backup_path)
    except OSError:
        return False, "Backup file cannot be read."

    if actual_checksum != expected_checksum:
        return False, "SHA-256 checksum mismatch."

    integrity = check_database(backup_path)

    if integrity != "ok":
        return False, f"Database integrity check failed: {integrity}"

    return True, "Backup integrity verified successfully."


# =====================================================
# RESTORATION
# =====================================================

def restore_backup(backup_path):
    start_time = time.time()

    valid, message = verify_backup(backup_path)

    if not valid:
        return False, message, 0

    temporary_path = Path("restore_temp.db")

    try:
        shutil.copy2(backup_path, temporary_path)

        # Verify the copied file before replacing the active database
        copied_checksum = calculate_checksum(temporary_path)
        original_checksum = calculate_checksum(backup_path)

        if copied_checksum != original_checksum:
            temporary_path.unlink(missing_ok=True)
            return False, "Restoration copy verification failed.", 0

        os.replace(temporary_path, DB_PATH)

        recovery_time = round(time.time() - start_time, 3)

        log_event(
            f"Database restored from {backup_path.name}. "
            f"Recovery time: {recovery_time} seconds"
        )

        return True, "Database restored successfully.", recovery_time

    except OSError as error:
        temporary_path.unlink(missing_ok=True)
        return False, f"Restoration failed: {error}", 0


# =====================================================
# DATA LOSS SIMULATION
# =====================================================

def simulate_data_loss():
    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("DELETE FROM notes")

    conn.commit()
    conn.close()

    log_event("Simulated data loss: All records deleted.")


# =====================================================
# RETENTION POLICY
# =====================================================

def apply_retention(days):
    current_time = time.time()
    deleted = 0

    for backup in list_backups():
        age = (
            current_time - backup.stat().st_mtime
        ) / 86400

        if age > days:
            backup.unlink()

            metadata_path = Path(str(backup) + ".json")

            if metadata_path.exists():
                metadata_path.unlink()

            deleted += 1

    if deleted:
        log_event(
            f"Retention policy applied. {deleted} old backup(s) deleted."
        )

    return deleted


# =====================================================
# APPLICATION INTERFACE
# =====================================================

st.title("🗄️ Backup & Recovery Management System")

st.write(
    "A database backup and recovery application demonstrating "
    "data protection, backup verification and restoration."
)

st.divider()

# =====================================================
# DASHBOARD
# =====================================================

st.header("📊 Database Dashboard")

records = get_records()
backups = list_backups()

database_size = (
    DB_PATH.stat().st_size / 1024
    if DB_PATH.exists() else 0
)

latest_status = "No backup"

if backups:
    valid, _ = verify_backup(backups[0])
    latest_status = "Verified" if valid else "Failed"

col1, col2, col3, col4 = st.columns(4)

with col1:
    st.metric("Total Records", get_record_count())

with col2:
    st.metric("Available Backups", len(backups))

with col3:
    st.metric("Database Size", f"{database_size:.2f} KB")

with col4:
    st.metric("Latest Backup Status", latest_status)

if backups:
    if latest_status == "Verified":
        st.success(f"Latest backup verified: {backups[0].name}")
    else:
        st.warning("The latest backup could not be verified.")

st.divider()

# =====================================================
# ADD RECORDS
# =====================================================

st.header("📝 Add and Manage Records")

with st.form("add_record_form"):
    title = st.text_input("Record Title")
    content = st.text_area("Record Content")

    submitted = st.form_submit_button("Add Record")

    if submitted:
        if title.strip() and content.strip():
            add_record(title.strip(), content.strip())
            st.success("Record added successfully!")
            st.rerun()
        else:
            st.warning("Please enter both title and content.")

# =====================================================
# EDIT RECORDS
# =====================================================

st.subheader("✏️ Edit Existing Records")

records = get_records()

if not records.empty:

    record_ids = records["id"].tolist()

    selected_edit_id = st.selectbox(
        "Select a record to edit",
        record_ids,
        format_func=lambda x: (
            f"ID {x} - "
            + str(
                records.loc[
                    records["id"] == x, "title"
                ].iloc[0]
            )
        ),
        key="edit_record_selection"
    )

    selected_record = records[
        records["id"] == selected_edit_id
    ].iloc[0]

    with st.form("edit_record_form"):

        edited_title = st.text_input(
            "Updated Title",
            value=str(selected_record["title"])
        )

        edited_content = st.text_area(
            "Updated Content",
            value=str(selected_record["content"])
        )

        save_edit = st.form_submit_button("Save Changes")

        if save_edit:
            if edited_title.strip() and edited_content.strip():

                update_record(
                    selected_edit_id,
                    edited_title.strip(),
                    edited_content.strip()
                )

                st.success("Record updated successfully!")
                st.rerun()

            else:
                st.warning("Title and content cannot be empty.")

else:
    st.info("No records available to edit.")

# =====================================================
# DELETE RECORDS
# =====================================================

st.subheader("🗑️ Delete Records")

records = get_records()

if not records.empty:

    delete_id = st.selectbox(
        "Select a record to delete",
        records["id"].tolist(),
        key="delete_record_selection"
    )

    confirm_delete = st.checkbox(
        "I confirm that I want to delete this record."
    )

    if st.button(
        "Delete Selected Record",
        disabled=not confirm_delete
    ):
        delete_record(delete_id)
        st.success("Record deleted successfully.")
        st.rerun()

st.subheader("Existing Records")

records = get_records()

if not records.empty:
    st.dataframe(records, use_container_width=True)
else:
    st.info("No records available. Add a record to get started.")

st.divider()

# =====================================================
# CREATE BACKUP
# =====================================================

st.header("💾 Database Backup")

st.write(
    "Create a separate database copy with its creation time, "
    "file size, record count and SHA-256 checksum."
)

if st.button("Create New Backup", type="primary"):
    try:
        backup_path = create_backup()
        st.success(f"Backup created successfully: {backup_path.name}")
        st.rerun()

    except Exception as error:
        st.error(f"Backup creation failed: {error}")

# =====================================================
# BACKUP HISTORY
# =====================================================

st.subheader("📁 Backup History")

backups = list_backups()

if backups:

    backup_data = []

    for backup in backups:

        metadata = get_metadata(backup)

        backup_data.append({
            "Backup File": backup.name,
            "Creation Time": metadata.get(
                "created_at", "Unknown"
            ),
            "File Size (KB)": metadata.get(
                "file_size",
                round(backup.stat().st_size / 1024, 2)
            ),
            "Records": metadata.get(
                "record_count", "Unknown"
            )
        })

    st.dataframe(
        pd.DataFrame(backup_data),
        use_container_width=True
    )

else:
    st.info("No backups created yet.")

st.divider()

# =====================================================
# SHA-256 VERIFICATION
# =====================================================

st.header("🔐 SHA-256 Checksum Verification")

backups = list_backups()

if backups:

    verify_selection = st.selectbox(
        "Select backup to verify",
        backups,
        format_func=lambda path: path.name,
        key="verify_selection"
    )

    if st.button("Verify Backup Integrity"):

        valid, message = verify_backup(verify_selection)

        if valid:
            st.success("✅ " + message)

            log_event(
                f"Backup verified: {verify_selection.name}"
            )

        else:
            st.error("❌ " + message)

            log_event(
                f"Backup verification failed: {verify_selection.name}"
            )

else:
    st.info("Create a backup before verifying its integrity.")

st.divider()

# =====================================================
# SIMULATE DATA LOSS
# =====================================================

st.header("⚠️ Simulate Data Loss")

st.write(
    "Delete all current database records to demonstrate "
    "how data can be recovered from a backup."
)

st.warning(
    "This action deletes all current records. "
    "Create a backup first if you want to restore them."
)

confirm_loss = st.checkbox(
    "I understand that this action will delete all current records."
)

if st.button(
    "Simulate Data Loss",
    disabled=not confirm_loss
):

    simulate_data_loss()

    st.error("Data loss simulation completed.")
    st.rerun()

st.divider()

# =====================================================
# RESTORATION PREVIEW
# =====================================================

st.header("♻️ Database Restoration")

backups = list_backups()

if backups:

    restore_selection = st.selectbox(
        "Select backup to restore",
        backups,
        format_func=lambda path: path.name,
        key="restore_selection"
    )

    metadata = get_metadata(restore_selection)

    valid, verification_message = verify_backup(
        restore_selection
    )

    st.subheader("Restoration Preview")

    preview_col1, preview_col2 = st.columns(2)

    with preview_col1:

        st.write("**Backup Filename:**")
        st.write(restore_selection.name)

        st.write("**Creation Time:**")
        st.write(metadata.get("created_at", "Unknown"))

        st.write("**Record Count:**")
        st.write(metadata.get("record_count", "Unknown"))

    with preview_col2:

        st.write("**Backup Size:**")
        st.write(
            f"{metadata.get('file_size', 0)} KB"
        )

        st.write("**SHA-256 Checksum:**")

        st.code(
            metadata.get("sha256", "Unavailable"),
            language=None
        )

        st.write("**Integrity Status:**")

        if valid:
            st.success(verification_message)
        else:
            st.error(verification_message)

    confirm_restore = st.checkbox(
        "I confirm that I want to replace the current database."
    )

    if st.button(
        "Restore Database",
        disabled=(not confirm_restore or not valid)
    ):

        success, message, recovery_time = restore_backup(
            restore_selection
        )

        if success:

            st.success(message)

            st.metric(
                "Recovery Time",
                f"{recovery_time} seconds"
            )

            st.rerun()

        else:
            st.error(message)

else:
    st.info("No backup available for restoration.")

st.divider()

# =====================================================
# BACKUP COMPARISON
# =====================================================

st.header("🔍 Backup Comparison")

backups = list_backups()

if len(backups) >= 2:

    backup_options = {
        backup.name: backup for backup in backups
    }

    compare_col1, compare_col2 = st.columns(2)

    with compare_col1:

        first_name = st.selectbox(
            "Select First Backup",
            list(backup_options.keys()),
            key="first_comparison"
        )

    with compare_col2:

        second_name = st.selectbox(
            "Select Second Backup",
            list(backup_options.keys()),
            index=1,
            key="second_comparison"
        )

    if first_name == second_name:

        st.warning("Please select two different backups.")

    else:

        first_backup = backup_options[first_name]
        second_backup = backup_options[second_name]

        first_meta = get_metadata(first_backup)
        second_meta = get_metadata(second_backup)

        comparison = pd.DataFrame([
            {
                "Property": "Creation Time",
                "First Backup": first_meta.get(
                    "created_at", "Unknown"
                ),
                "Second Backup": second_meta.get(
                    "created_at", "Unknown"
                )
            },
            {
                "Property": "File Size (KB)",
                "First Backup": first_meta.get(
                    "file_size", "Unknown"
                ),
                "Second Backup": second_meta.get(
                    "file_size", "Unknown"
                )
            },
            {
                "Property": "Record Count",
                "First Backup": first_meta.get(
                    "record_count", "Unknown"
                ),
                "Second Backup": second_meta.get(
                    "record_count", "Unknown"
                )
            },
            {
                "Property": "SHA-256 Checksum",
                "First Backup": first_meta.get(
                    "sha256", "Unknown"
                ),
                "Second Backup": second_meta.get(
                    "sha256", "Unknown"
                )
            }
        ])

        st.dataframe(
            comparison,
            use_container_width=True,
            hide_index=True
        )

        first_valid, _ = verify_backup(first_backup)
        second_valid, _ = verify_backup(second_backup)

        result_col1, result_col2 = st.columns(2)

        with result_col1:

            st.write("**First Backup Status**")

            if first_valid:
                st.success("Verified")
            else:
                st.error("Verification Failed")

        with result_col2:

            st.write("**Second Backup Status**")

            if second_valid:
                st.success("Verified")
            else:
                st.error("Verification Failed")

        if first_meta.get("sha256") == second_meta.get("sha256"):

            st.info("Both backups have matching checksums.")

        else:

            st.info(
                "The backups have different checksums. "
                "Their contents or database states may differ."
            )

else:
    st.info("Create at least two backups to compare them.")

st.divider()

# =====================================================
# RESOURCE COMPARISON
# =====================================================

st.header("📈 Resource Comparison")

comparison_data = []

current_size = (
    DB_PATH.stat().st_size / 1024
    if DB_PATH.exists() else 0
)

comparison_data.append({
    "File": "Current Database",
    "Size (KB)": round(current_size, 2)
})

for backup in list_backups():

    comparison_data.append({
        "File": backup.name,
        "Size (KB)": round(
            backup.stat().st_size / 1024, 2
        )
    })

resource_df = pd.DataFrame(comparison_data)

if not resource_df.empty:

    st.bar_chart(
        resource_df.set_index("File")["Size (KB)"]
    )

    st.dataframe(
        resource_df,
        use_container_width=True
    )

st.divider()

# =====================================================
# DOWNLOAD BACKUPS
# =====================================================

st.header("⬇️ Download Backups")

backups = list_backups()

if backups:

    download_selection = st.selectbox(
        "Choose a backup to download",
        backups,
        format_func=lambda path: path.name,
        key="download_selection"
    )

    with open(download_selection, "rb") as file:

        st.download_button(
            label="Download Selected Backup",
            data=file.read(),
            file_name=download_selection.name,
            mime="application/octet-stream"
        )

else:
    st.info("No backups available for download.")

st.divider()

# =====================================================
# RETENTION POLICY
# =====================================================

st.header("🧹 Backup Retention Policy")

st.write(
    "Remove backup files older than the selected number of days."
)

retention_days = st.number_input(
    "Keep backups for how many days?",
    min_value=1,
    max_value=365,
    value=30
)

if st.button("Apply Retention Policy"):

    deleted = apply_retention(retention_days)

    st.success(
        f"Retention policy applied. {deleted} old backup(s) deleted."
    )

    st.rerun()

st.divider()

# =====================================================
# SECURITY AND INTEGRITY CHECKS
# =====================================================

st.header("🛡️ Security and Integrity Checks")

security_col1, security_col2 = st.columns(2)

with security_col1:

    st.subheader("Active Database")

    if DB_PATH.exists():

        result = check_database(DB_PATH)

        if result == "ok":
            st.success("Database integrity: OK")
        else:
            st.error(f"Database integrity issue: {result}")

        st.write("SHA-256 Checksum:")

        st.code(
            calculate_checksum(DB_PATH),
            language=None
        )

with security_col2:

    st.subheader("Backup Verification")

    backups = list_backups()

    if backups:

        verified_count = 0

        for backup in backups:

            valid, _ = verify_backup(backup)

            if valid:
                verified_count += 1

        st.metric(
            "Verified Backups",
            f"{verified_count}/{len(backups)}"
        )

        if verified_count == len(backups):
            st.success("All available backups passed verification.")
        else:
            st.warning(
                "One or more backups failed verification."
            )

    else:
        st.info("No backups available.")

st.divider()

# =====================================================
# ACTIVITY AND AUDIT LOGS
# =====================================================

st.header("📋 Activity and Audit Logs")

logs = read_logs()

if logs:

    for entry in reversed(logs):
        st.text(entry.rstrip())

    st.download_button(
        label="Download Activity Logs (.txt)",
        data="".join(logs),
        file_name="activity_log.txt",
        mime="text/plain"
    )

    log_df = pd.DataFrame({
        "Activity": [
            entry.rstrip() for entry in logs
        ]
    })

    csv_buffer = io.StringIO()

    log_df.to_csv(
        csv_buffer,
        index=False
    )

    st.download_button(
        label="Download Audit Logs (.csv)",
        data=csv_buffer.getvalue(),
        file_name="activity_log.csv",
        mime="text/csv"
    )

else:
    st.info("No activity recorded yet.")

# =====================================================
# FOOTER
# =====================================================

st.divider()

st.caption(
    "Backup & Recovery Management System | "
    "Developed by Aman Yadav, Setika Munjal, and Aditya Sharma"
)
