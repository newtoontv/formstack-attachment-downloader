#!/bin/bash
TOKEN="YOUR_API_TOKEN_HERE"
FORM_ID=0
BASE_URL="https://www.formstack.com/api/v2025"
OUTPUT_DIR="attachments_${FORM_ID}"

echo "Downloading attachments from form ${FORM_ID}..."
mkdir -p "$OUTPUT_DIR"

echo "Fetching submissions..."
curl -s -H "Authorization: Bearer $TOKEN" \
     "${BASE_URL}/forms/${FORM_ID}/submissions?pageNumber=1&pageSize=100&order=DESC&data=true" \
     > submissions.json

if command -v jq &> /dev/null; then
    jq -r '.submissions[] | select(.data != null and .data != []) | 
           .id as $sub_id | 
           .data | to_entries[] | 
           select(.value.type == "file") | 
           "\($sub_id) \(.key) \(.value.label // "file")"' \
    submissions.json | while read submission_id field_id label; do
        filename=$(echo "$label" | sed 's/[^a-zA-Z0-9._-]/-/g')
        output_file="${OUTPUT_DIR}/${field_id}_${filename}"
        
        echo "Downloading ${field_id}_${filename}..."
        curl -s -H "Authorization: Bearer $TOKEN" \
             "${BASE_URL}/submissions/${submission_id}/upload?fieldId=${field_id}" \
             -o "$output_file"
        
        if [ -f "$output_file" ] && [ -s "$output_file" ]; then
            if head -1 "$output_file" | grep -q "<html\|<!DOCTYPE"; then
                rm "$output_file"
                echo "  FAILED (external link)"
            else
                size=$(stat -f%z "$output_file" 2>/dev/null || stat -c%s "$output_file" 2>/dev/null)
                echo "  OK ($(numfmt --to=iec-i --suffix=B $size 2>/dev/null || echo "${size} bytes"))"
            fi
        else
            echo "  FAILED"
        fi
    done
else
    echo "jq not found. Install it for automatic extraction:"
    echo "  macOS: brew install jq"
    echo "  Linux: apt-get install jq"
fi

echo ""
echo "Done! Files saved to: ${OUTPUT_DIR}/"
