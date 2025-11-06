import boto3

# Path to your PDF file
PDF_FILE_PATH = 'data/asi_data.pdf'

import boto3
import time

def upload_file_to_s3(file_path, bucket_name, object_name):
    """Upload a file to an S3 bucket."""
    s3_client = boto3.client('s3')
    try:
        s3_client.upload_file(file_path, bucket_name, object_name)
        print(f"File uploaded to s3://{bucket_name}/{object_name}")
    except Exception as e:
        print(f"Error uploading file to S3: {e}")
        return False
    return True

def start_textract_job(bucket_name, object_name, aws_region):
    """Starts an asynchronous Textract text detection job."""
    textract_client = boto3.client('textract', region_name=aws_region)
    print("Starting Textract job...")
    response = textract_client.start_document_text_detection(
        DocumentLocation={
            'S3Object': {
                'Bucket': bucket_name,
                'Name': object_name
            }
        }
    )
    return response['JobId']

def get_textract_job_results(job_id, aws_region):
    """Polls for and retrieves the Textract job results."""
    textract_client = boto3.client('textract', region_name=aws_region)
    
    # Poll for the job status
    print(f"Polling for job {job_id} to complete...")
    status = 'IN_PROGRESS'
    while status == 'IN_PROGRESS':
        response = textract_client.get_document_text_detection(JobId=job_id)
        status = response['JobStatus']
        print(f"Job status: {status}")
        if status != 'IN_PROGRESS':
            break
        time.sleep(5)  # Wait for 5 seconds before polling again

    if status == 'SUCCEEDED':
        # Get and concatenate the results from all pages
        full_text = []
        next_token = None
        while True:
            kwargs = {'JobId': job_id}
            if next_token:
                kwargs['NextToken'] = next_token
            
            response = textract_client.get_document_text_detection(**kwargs)
            for block in response['Blocks']:
                if block['BlockType'] == 'LINE':
                    full_text.append(block['Text'])
            
            next_token = response.get('NextToken')
            if not next_token:
                break
        return "\n".join(full_text)
    else:
        print(f"Textract job failed with status: {status}")
        return None

# --- Main execution block ---
if __name__ == "__main__":
    # Specify your AWS details
    # Replace with your AWS credentials and region
    AWS_ACCESS_KEY_ID = 'AKIA3VRD44Q6Y5T7CWM2'
    AWS_SECRET_ACCESS_KEY = '9T0snJifiH/Tmd4iax2BzpxeIN/cTxaS5G9UrHCl'
    AWS_REGION = 'us-east-1'
    S3_BUCKET_NAME = 'textract-console-us-east-1-4ce71c4f-bd4f-4c4c-8d27-d320cec870dc'
    LOCAL_PDF_PATH = 'data/asi_data.pdf'
    S3_OBJECT_KEY = 'data/asi_data.pdf'

    # 1. Upload the local PDF to S3
    if upload_file_to_s3(LOCAL_PDF_PATH, S3_BUCKET_NAME, S3_OBJECT_KEY):
        
        # 2. Start the Textract job
        job_id = start_textract_job(S3_BUCKET_NAME, S3_OBJECT_KEY, AWS_REGION)
        
        if job_id:
            # 3. Get the job results
            extracted_text = get_textract_job_results(job_id, AWS_REGION)
            
            if extracted_text:
                print("\n--- Extracted Text ---")
                print(extracted_text)
            else:
                print("Could not retrieve text from the PDF.")
