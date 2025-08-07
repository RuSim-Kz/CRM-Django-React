from celery import shared_task
from .models import AvitoAccount

@shared_task
def refresh_avito_tokens():
    """Обходит все активные Avito аккаунты и обновляет токены, если необходимо"""
    accounts = AvitoAccount.objects.filter(is_active=True)
    updated_count = 0

    for account in accounts:
        if account.is_token_expired():
            success = account.request_access_token()
            if success:
                updated_count += 1

    print(f"🔄 Обновление токенов завершено. Обновлено {updated_count} аккаунтов.")