from django.core.management.base import BaseCommand
from botocore.exceptions import ClientError, EndpointConnectionError
import boto3
import os

class Command(BaseCommand):
    help = 'Create default S3 bucket'

    def handle(self, *args, **options):
        client = boto3.client(
            's3',
            endpoint_url=os.getenv("MINIO_ENDPOINT"),
            aws_access_key_id=os.getenv("MINIO_ROOT_USER"),
            aws_secret_access_key=os.getenv("MINIO_ROOT_PASSWORD"),
            region_name="ru-central1",
            config=boto3.session.Config(
                signature_version='s3v4',
                connect_timeout=10,
                retries={'max_attempts': 3}
            )
        )
        
        bucket_name = os.getenv("MINIO_BUCKET_NAME")

        try:
            client.head_bucket(Bucket=bucket_name)
            self.stdout.write(self.style.SUCCESS(f'Bucket "{bucket_name}" already exists'))
        except ClientError as e:
            error_code = int(e.response.get('Error', {}).get('Code', 500))
            if error_code == 404:
                try:
                    client.create_bucket(Bucket=bucket_name)
                    self.stdout.write(self.style.SUCCESS(f'Bucket "{bucket_name}" created successfully'))
                except Exception as create_error:
                    self.stdout.write(self.style.ERROR(f'Creation error: {str(create_error)}'))
            else:
                self.stdout.write(self.style.ERROR(f'Connection error: {str(e)}'))
        except EndpointConnectionError as ec_error:
            self.stdout.write(self.style.ERROR(f'Cannot connect to MinIO: {str(ec_error)}'))