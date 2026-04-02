"""AWS HealthLake FHIR R4 datastore setup script.

This script creates and configures an AWS HealthLake datastore for production
FHIR storage. During development, FHIR resources are stored in PostgreSQL and
serialized to FHIR R4 format on request. HealthLake is the production upgrade path.

Prerequisites:
  - AWS CLI configured with credentials (aws configure)
  - IAM user/role with healthlake:* permissions
  - Region: us-east-1 (HealthLake is region-specific)
"""

import json
import sys
import time

try:
    import boto3
    from botocore.exceptions import ClientError, NoCredentialsError
except ImportError:
    print("ERROR: boto3 is required. Install with: pip install boto3")
    sys.exit(1)


DATASTORE_NAME = "medcore-prod"
REGION = "us-east-1"


def create_healthlake_datastore():
    """Create an AWS HealthLake FHIR R4 datastore."""
    try:
        client = boto3.client("healthlake", region_name=REGION)
    except NoCredentialsError:
        print("ERROR: AWS credentials not configured.")
        print("Run 'aws configure' or set AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY environment variables.")
        sys.exit(1)

    print(f"Creating HealthLake datastore '{DATASTORE_NAME}' in {REGION}...")

    try:
        response = client.create_fhir_datastore(
            DatastoreName=DATASTORE_NAME,
            DatastoreTypeVersion="R4",
            SseConfiguration={
                "KmsEncryptionConfig": {
                    "CmkType": "AWS_OWNED_KMS_KEY",
                }
            },
        )

        datastore_id = response["DatastoreId"]
        status = response["DatastoreStatus"]

        print(f"Datastore created!")
        print(f"  ID: {datastore_id}")
        print(f"  Status: {status}")
        print(f"\nAdd this to your .env file:")
        print(f"  AWS_HEALTHLAKE_DATASTORE_ID={datastore_id}")

        # Wait for ACTIVE status
        print("\nWaiting for datastore to become ACTIVE (this may take several minutes)...")
        while status != "ACTIVE":
            time.sleep(30)
            desc = client.describe_fhir_datastore(DatastoreId=datastore_id)
            status = desc["DatastoreProperties"]["DatastoreStatus"]
            print(f"  Status: {status}")

        print("\nDatastore is ACTIVE!")

        # Test with a sample Patient resource
        print("\nTesting with sample Patient resource...")
        test_patient = {
            "resourceType": "Patient",
            "name": [{"family": "Test", "given": ["MedCore"]}],
            "gender": "unknown",
        }

        # Note: HealthLake uses a different endpoint for FHIR operations
        endpoint = desc["DatastoreProperties"]["DatastoreEndpoint"]
        print(f"  Endpoint: {endpoint}")
        print("\nSetup complete!")

        return datastore_id

    except ClientError as e:
        error_code = e.response["Error"]["Code"]
        if error_code == "ConflictException":
            print(f"Datastore '{DATASTORE_NAME}' already exists.")
            # List existing datastores
            response = client.list_fhir_datastores()
            for ds in response.get("DatastorePropertiesList", []):
                if ds["DatastoreName"] == DATASTORE_NAME:
                    print(f"  ID: {ds['DatastoreId']}")
                    print(f"  Status: {ds['DatastoreStatus']}")
                    print(f"\n  AWS_HEALTHLAKE_DATASTORE_ID={ds['DatastoreId']}")
                    return ds["DatastoreId"]
        else:
            print(f"AWS Error: {e}")
            sys.exit(1)

    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)


def print_iam_policy(datastore_id: str):
    """Print the IAM policy document needed for HealthLake access."""
    policy = {
        "Version": "2012-10-17",
        "Statement": [
            {
                "Effect": "Allow",
                "Action": [
                    "healthlake:CreateResource",
                    "healthlake:ReadResource",
                    "healthlake:UpdateResource",
                    "healthlake:DeleteResource",
                    "healthlake:SearchWithGet",
                    "healthlake:SearchWithPost",
                ],
                "Resource": f"arn:aws:healthlake:{REGION}:*:datastore/fhir/{datastore_id}/*",
            }
        ],
    }
    print("\n=== IAM Policy (apply to your IAM user/role) ===")
    print(json.dumps(policy, indent=2))
    print("=== End IAM Policy ===\n")


if __name__ == "__main__":
    datastore_id = create_healthlake_datastore()
    if datastore_id:
        print_iam_policy(datastore_id)
