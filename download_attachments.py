#!/usr/bin/env python3
"""Formstack Attachment Downloader - Downloads file attachments from form submissions"""

import json
import os
import re
import sys
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

API_TOKEN = "YOUR_API_TOKEN_HERE"
FORM_ID = 0
BASE_URL = "https://www.formstack.com/api/v2025"
OUTPUT_DIR = f"attachments_{FORM_ID}"

def create_session():
    session = requests.Session()
    retry = Retry(total=3, backoff_factor=1, status_forcelist=[429, 500, 502, 503, 504])
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("https://", adapter)
    return session

def get_submissions(session, form_id, page=1):
    url = f"{BASE_URL}/forms/{form_id}/submissions"
    params = {"pageNumber": page, "pageSize": 100, "order": "DESC", "data": "true"}
    headers = {"Authorization": f"Bearer {API_TOKEN}", "Accept": "application/json"}
    
    try:
        response = session.get(url, headers=headers, params=params, timeout=30)
        response.raise_for_status()
        data = response.json()
        return data.get("submissions", []), len(data.get("submissions", [])) > 0
    except requests.exceptions.HTTPError as e:
        if e.response.status_code == 401:
            print("Error: Authentication failed. Check your API token.", file=sys.stderr)
        elif e.response.status_code == 403:
            print("Error: Access forbidden. Check form permissions.", file=sys.stderr)
        elif e.response.status_code == 404:
            print(f"Error: Form {form_id} not found.", file=sys.stderr)
        else:
            print(f"Error: {e.response.status_code} - {e.response.text}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"Error fetching submissions: {e}", file=sys.stderr)
        sys.exit(1)

def download_file(session, submission_id, field_id, filepath, index=None):
    url = f"{BASE_URL}/submissions/{submission_id}/upload"
    params = {"fieldId": field_id}
    if index is not None:
        params["index"] = index
    headers = {"Authorization": f"Bearer {API_TOKEN}", "Accept": "*/*"}
    
    try:
        response = session.get(url, headers=headers, params=params, stream=True, timeout=30, allow_redirects=True)
        response.raise_for_status()
        
        os.makedirs(os.path.dirname(filepath) if os.path.dirname(filepath) else '.', exist_ok=True)
        
        content_disp = response.headers.get('Content-Disposition', '')
        if 'filename=' in content_disp:
            filename_match = re.findall(r'filename\*?=["\']?([^"\';\s]+)["\']?', content_disp)
            if filename_match:
                filename = filename_match[0]
                if filename.startswith("UTF-8''"):
                    from urllib.parse import unquote
                    filename = unquote(filename[7:])
                filepath = os.path.join(os.path.dirname(filepath), filename)
        
        with open(filepath, 'wb') as f:
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)
        
        file_size = os.path.getsize(filepath)
        if file_size > 0:
            with open(filepath, 'rb') as f:
                header = f.read(1024).lower()
                if (b'<html' in header or b'<!doctype' in header or b'<body' in header or b'content-type: text/html' in header):
                    os.remove(filepath)
                    return False
            return True
        return False
    except:
        return False

def extract_file_fields(submission):
    files = []
    submission_id = submission.get("id", "")
    data = submission.get("data", {})
    
    if isinstance(data, dict):
        for field_id, field_data in data.items():
            if isinstance(field_data, dict) and field_data.get("type") == "file":
                value = field_data.get("value", "")
                if value:
                    if isinstance(value, list):
                        for idx in range(len(value)):
                            files.append({"submission_id": submission_id, "field_id": field_id, "index": idx, "label": field_data.get("label", f"field_{field_id}")})
                    else:
                        files.append({"submission_id": submission_id, "field_id": field_id, "index": None, "label": field_data.get("label", f"field_{field_id}")})
    elif isinstance(data, list):
        for field in data:
            if isinstance(field, dict) and field.get("type") == "file":
                field_id = field.get("fieldId", "")
                value = field.get("value", "")
                if value:
                    if isinstance(value, list):
                        for idx in range(len(value)):
                            files.append({"submission_id": submission_id, "field_id": field_id, "index": idx, "label": field.get("label", f"field_{field_id}")})
                    else:
                        files.append({"submission_id": submission_id, "field_id": field_id, "index": None, "label": field.get("label", f"field_{field_id}")})
    
    return files

def main():
    print(f"Downloading attachments from form {FORM_ID}...\n")
    
    session = create_session()
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    
    all_submissions = []
    page = 1
    while True:
        submissions, has_more = get_submissions(session, FORM_ID, page)
        if not submissions:
            break
        all_submissions.extend(submissions)
        print(f"Fetched page {page}: {len(submissions)} submissions")
        if not has_more:
            break
        page += 1
    
    print(f"\nTotal submissions: {len(all_submissions)}\n")
    
    all_files = []
    for submission in all_submissions:
        all_files.extend(extract_file_fields(submission))
    
    if not all_files:
        print("No file attachments found in submissions.")
        return
    
    print(f"Found {len(all_files)} file attachment(s) to download\n")
    
    downloaded = skipped = failed = 0
    
    for file_info in all_files:
        submission_id = file_info["submission_id"]
        field_id = file_info["field_id"]
        index = file_info["index"]
        label = file_info["label"]
        
        filename = f"{field_id}_{label}_{index}" if index is not None else f"{field_id}_{label}"
        filename = re.sub(r'[^\w\s.-]', '', filename).strip()
        filepath = os.path.join(OUTPUT_DIR, filename)
        
        if os.path.exists(filepath):
            print(f"Skipping {filename} (already exists)")
            skipped += 1
            continue
        
        print(f"Downloading {filename}...", end=" ", flush=True)
        success = download_file(session, submission_id, field_id, filepath, index)
        
        if success and os.path.exists(filepath):
            file_size = os.path.getsize(filepath)
            print(f"OK ({file_size:,} bytes)")
            downloaded += 1
        else:
            print("FAILED (external link or not available)")
            failed += 1
    
    print(f"\n{'='*50}")
    print(f"Downloaded: {downloaded}")
    print(f"Skipped: {skipped}")
    print(f"Failed/External: {failed}")
    print(f"Total: {len(all_files)}")
    print(f"\nFiles saved to: {OUTPUT_DIR}/")

if __name__ == "__main__":
    main()
