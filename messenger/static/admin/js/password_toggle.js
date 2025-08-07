document.addEventListener('DOMContentLoaded', function () {
    const passwordFields = document.querySelectorAll('input[type="password"]');
    
    passwordFields.forEach(field => {
        // Создаем контейнер для кнопки
        const toggleContainer = document.createElement('div');
        toggleContainer.className = 'password-toggle';
        toggleContainer.setAttribute('aria-label', 'Показать/скрыть пароль');
        toggleContainer.setAttribute('role', 'button');
        toggleContainer.setAttribute('tabindex', '0');
        
        // SVG-иконки для показа/скрытия
        const eyeIcon = `
            <svg class="eye-icon" viewBox="0 0 24 24" width="20" height="20">
                <path d="M12 4.5C7 4.5 2.73 7.61 1 12c1.73 4.39 6 7.5 11 7.5s9.27-3.11 11-7.5c-1.73-4.39-6-7.5-11-7.5zM12 17c-2.76 0-5-2.24-5-5s2.24-5 5-5 5 2.24 5 5-2.24 5-5 5zm0-8c-1.66 0-3 1.34-3 3s1.34 3 3 3 3-1.34 3-3-1.34-3-3-3z"/>
            </svg>
        `;
        
        const eyeOffIcon = `
            <svg class="eye-off-icon" viewBox="0 0 24 24" width="20" height="20">
                <path d="M12 7c2.76 0 5 2.24 5 5 0 .65-.13 1.26-.36 1.83l2.92 2.92c1.51-1.26 2.7-2.89 3.43-4.75-1.73-4.39-6-7.5-11-7.5-1.4 0-2.74.25-3.98.7l2.16 2.16C10.74 7.13 11.35 7 12 7zM2 4.27l2.28 2.28.46.46A15.49 15.49 0 0 0 1.46 12c1.73 4.39 6 7.5 11 7.5 1.68 0 3.29-.42 4.75-1.16l.46.46L19.73 22 21 20.73 3.27 3 2 4.27zM7.53 9.8l1.55 1.55c-.05.21-.08.43-.08.65 0 1.66 1.34 3 3 3 .22 0 .44-.03.65-.08l1.55 1.55c-.67.33-1.41.53-2.2.53-2.76 0-5-2.24-5-5 0-.79.2-1.53.53-2.2zm4.31-.78 3.15 3.15.02-.16c0-1.66-1.34-3-3-3l-.17.01z"/>
            </svg>
        `;

        // Вставляем иконки в контейнер
        toggleContainer.innerHTML = `
            <div class="icon-wrapper">
                <div class="icon show">${eyeIcon}</div>
                <div class="icon hide">${eyeOffIcon}</div>
            </div>
        `;

        // Добавляем стили через CSS
        const style = document.createElement('style');
        style.textContent = `
            .password-toggle {
                display: inline-flex;
                align-items: center;
                justify-content: center;
                width: 32px;
                height: 32px;
                margin-left: 8px;
                cursor: pointer;
                border: none;
                background: transparent;
                transition: all 0.3s ease;
                border-radius: 4px;
            }

            .password-toggle:focus {
                outline: none;
                box-shadow: 0 0 0 2px rgba(0, 123, 255, 0.5);
            }

            .password-toggle:hover {
                transform: scale(1.1);
            }

            .password-toggle:active {
                transform: scale(0.95);
            }

            .icon-wrapper {
                position: relative;
                width: 20px;
                height: 20px;
            }

            .icon {
                position: absolute;
                top: 0;
                left: 0;
                opacity: 0;
                transition: opacity 0.3s ease;
            }

            .icon.show {
                opacity: 1;
            }

            .eye-icon,
            .eye-off-icon {
                fill: #667781;
            }

            .password-toggle.show .icon.show {
                opacity: 0;
            }

            .password-toggle.show .icon.hide {
                opacity: 1;
            }
        `;

        // Добавляем стиль в документ
        document.head.appendChild(style);

        // Вставляем кнопку после поля ввода
        field.parentNode.insertBefore(toggleContainer, field.nextSibling);

        // Добавляем обработчики событий
        toggleContainer.addEventListener('click', () => {
            const isPassword = field.type === 'password';
            field.type = isPassword ? 'text' : 'password';
            toggleContainer.classList.toggle('show', !isPassword);
        });

        // Обновляем состояние кнопки при изменении поля
        field.addEventListener('input', () => {
            toggleContainer.style.display = field.value ? 'inline-flex' : 'none';
        });

        // Инициальное состояние кнопки
        toggleContainer.style.display = field.value ? 'inline-flex' : 'none';
    });
});