document.addEventListener('DOMContentLoaded', () => {
    // State
    let cart = JSON.parse(localStorage.getItem('cart')) || {};

    // Telegram Web App
    const twa = window.Telegram ? window.Telegram.WebApp : null;
    if (twa) {
        twa.ready();
        twa.expand();
        // Setup HapticFeedback if available
        if (twa.HapticFeedback) {
            window.haptic = twa.HapticFeedback;
        }
    }

    // Elements
    const badge = document.getElementById('cart-badge');
    const floatBadge = document.getElementById('float-cart-badge');
    const toggleBtn = document.getElementById('cart-toggle');
    const floatToggleBtn = document.getElementById('floating-cart-btn');
    const overlay = document.getElementById('cart-overlay');
    const closeBtn = document.getElementById('cart-close');
    const cartItemsContainer = document.getElementById('cart-items');
    const cartTotalPrice = document.getElementById('cart-total-price');
    const checkoutForm = document.getElementById('checkout-form');
    const header = document.getElementById('main-header');

    // Haptic wrapper
    function vibrate(style = 'light') {
        if (window.haptic) {
            window.haptic.impactOccurred(style);
        }
    }

    // ---- Header scroll effect ----
    window.addEventListener('scroll', () => {
        if (window.scrollY > 60) {
            header.classList.add('scrolled');
        } else {
            header.classList.remove('scrolled');
        }
    });

    // ---- Scroll Reveal Animation ----
    const observerOptions = {
        root: null,
        rootMargin: '0px',
        threshold: 0.1
    };

    const revealObserver = new IntersectionObserver((entries, observer) => {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                entry.target.classList.add('visible');
                observer.unobserve(entry.target);
            }
        });
    }, observerOptions);

    document.querySelectorAll('.menu-card, .reveal').forEach(el => {
        revealObserver.observe(el);
    });

    // ---- Category filter tabs with smooth scroll ----
    const categoryChips = document.querySelectorAll('.category-chip[data-target]');
    const categoryGroups = document.querySelectorAll('.category-group');

    categoryChips.forEach(chip => {
        chip.addEventListener('click', () => {
            vibrate('light');
            
            categoryChips.forEach(c => c.classList.remove('active'));
            chip.classList.add('active');
            
            const target = chip.getAttribute('data-target');
            categoryGroups.forEach(group => {
                if (target === 'all') {
                    group.style.display = '';
                } else {
                    group.style.display = group.id === target ? '' : 'none';
                }
            });

            // Smooth scroll to the menu section
            const menuSection = document.getElementById('menu');
            if (menuSection) {
                const headerOffset = 100;
                const elementPosition = menuSection.getBoundingClientRect().top;
                const offsetPosition = elementPosition + window.pageYOffset - headerOffset;
                
                window.scrollTo({
                    top: offsetPosition,
                    behavior: "smooth"
                });
            }

            // Re-trigger reveal animations for newly shown items
            setTimeout(() => {
                document.querySelectorAll('.menu-card').forEach(el => {
                    if (el.getBoundingClientRect().top < window.innerHeight) {
                        el.classList.add('visible');
                    } else {
                        el.classList.remove('visible');
                        revealObserver.observe(el);
                    }
                });
            }, 100);
        });
    });

    // ---- Ripple Effect for Buttons ----
    function createRipple(event) {
        const button = event.currentTarget;
        const circle = document.createElement('span');
        const diameter = Math.max(button.clientWidth, button.clientHeight);
        const radius = diameter / 2;

        const rect = button.getBoundingClientRect();
        
        // Handle click coordinates or center if triggered by code
        const clientX = event.clientX || rect.left + radius;
        const clientY = event.clientY || rect.top + radius;

        circle.style.width = circle.style.height = `${diameter}px`;
        circle.style.left = `${clientX - rect.left - radius}px`;
        circle.style.top = `${clientY - rect.top - radius}px`;
        circle.classList.add('ripple-wave');

        const ripple = button.querySelector('.ripple-wave');
        if (ripple) {
            ripple.remove();
        }

        button.appendChild(circle);
    }

    document.querySelectorAll('.btn-add, .btn-checkout, .category-chip, .hero-cta').forEach(btn => {
        btn.classList.add('ripple');
        btn.addEventListener('click', createRipple);
    });

    function escapeHtml(value) {
        return String(value ?? '').replace(/[&<>"']/g, ch => ({
            '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
        }[ch]));
    }

    // ---- Toast ----
    function showToast(message, type = '') {
        let toast = document.querySelector('.toast');
        if (!toast) {
            toast = document.createElement('div');
            document.body.appendChild(toast);
        }
        
        let icon = 'ℹ️';
        if (type === 'success') icon = '✅';
        if (type === 'error') icon = '❌';

        toast.innerHTML = `<span class="toast-icon">${icon}</span> <span class="toast-text">${escapeHtml(message)}</span>`;
        toast.className = 'toast' + (type ? ' ' + type : '');
        
        requestAnimationFrame(() => {
            toast.classList.add('show');
            vibrate(type === 'error' ? 'error' : (type === 'success' ? 'success' : 'light'));
            setTimeout(() => toast.classList.remove('show'), 2800);
        });
    }

    // ---- Cart logic ----
    // Animate numbers
    function animateValue(obj, start, end, duration) {
        let startTimestamp = null;
        const step = (timestamp) => {
            if (!startTimestamp) startTimestamp = timestamp;
            const progress = Math.min((timestamp - startTimestamp) / duration, 1);
            obj.innerHTML = Number(Math.floor(progress * (end - start) + start)).toLocaleString('ru-RU');
            if (progress < 1) {
                window.requestAnimationFrame(step);
            } else {
                obj.innerHTML = Number(end).toLocaleString('ru-RU');
            }
        };
        window.requestAnimationFrame(step);
    }

    function formatPrice(price) {
        return Number(price).toLocaleString('ru-RU');
    }

    function updateCartUI(animatePrice = true) {
        let count = 0;
        let total = 0;
        
        // Only clear if we need to full re-render, normally we might want to diff
        cartItemsContainer.innerHTML = '';

        const keys = Object.keys(cart);
        keys.forEach(id => {
            const item = cart[id];
            count += item.qty;
            total += item.price * item.qty;

            const div = document.createElement('div');
            div.className = 'cart-item';
            div.innerHTML = `
                <div class="cart-item-info">
                    <h4>${escapeHtml(item.name)}</h4>
                    <span class="cart-item-price">${formatPrice(item.price * item.qty)} ${window.CURRENCY}</span>
                </div>
                <div class="cart-item-controls">
                    <button class="qty-btn dec ripple" data-id="${escapeHtml(id)}">−</button>
                    <span class="cart-item-qty">${item.qty}</span>
                    <button class="qty-btn inc ripple" data-id="${escapeHtml(id)}">+</button>
                </div>
            `;
            cartItemsContainer.appendChild(div);
        });

        if (count === 0) {
            cartItemsContainer.innerHTML = `
                <div class="cart-empty-msg">
                    <span style="font-size: 3rem; display: block; margin-bottom: 10px;">🍽️</span>
                    Корзина пуста.<br>Добавьте вкусные блюда!
                </div>
            `;
        }

        badge.textContent = count;
        if (floatBadge) floatBadge.textContent = count;
        
        // Hide floating cart if empty, show if has items
        if (floatToggleBtn) {
            if (count > 0) {
                floatToggleBtn.style.display = 'flex';
            } else {
                floatToggleBtn.style.display = 'none';
            }
        }

        const currentTotalText = cartTotalPrice.textContent.replace(/\D/g, '');
        const currentTotal = currentTotalText ? parseInt(currentTotalText) : 0;
        
        if (animatePrice && currentTotal !== total) {
            animateValue(cartTotalPrice, currentTotal, total, 400);
        } else {
            cartTotalPrice.textContent = formatPrice(total);
        }
        
        localStorage.setItem('cart', JSON.stringify(cart));

        // Badge bump animation
        badge.classList.remove('bump');
        if (floatBadge) floatBadge.classList.remove('bump');
        void badge.offsetWidth; // reflow
        badge.classList.add('bump');
        if (floatBadge) floatBadge.classList.add('bump');

        // Attach listeners to +/- buttons
        document.querySelectorAll('.qty-btn').forEach(btn => {
            btn.addEventListener('click', createRipple);
            btn.addEventListener('click', (e) => {
                const id = e.currentTarget.getAttribute('data-id');
                if (e.currentTarget.classList.contains('inc')) {
                    cart[id].qty++;
                    vibrate('light');
                } else {
                    cart[id].qty--;
                    vibrate('medium');
                    if (cart[id].qty <= 0) {
                        delete cart[id];
                        // Add exit animation class before removing from DOM in next render
                        e.currentTarget.closest('.cart-item').style.opacity = '0';
                        e.currentTarget.closest('.cart-item').style.transform = 'translateX(20px)';
                    }
                }
                setTimeout(() => updateCartUI(true), 50);
            });
        });
    }

    // ---- Add to cart buttons ----
    document.querySelectorAll('.btn-add, .btn-add-float').forEach(btn => {
        btn.addEventListener('click', (e) => {
            e.stopPropagation();
            vibrate('medium');
            
            const id = btn.getAttribute('data-id');
            const name = btn.getAttribute('data-name');
            const price = parseFloat(btn.getAttribute('data-price'));

            if (!cart[id]) {
                cart[id] = { id, name, price, qty: 0 };
            }
            cart[id].qty++;
            updateCartUI();

            // Visual feedback
            if (btn.classList.contains('btn-add')) {
                btn.classList.add('added');
                btn.innerHTML = '<span>✓ Добавлено</span>';
                setTimeout(() => {
                    btn.classList.remove('added');
                    btn.innerHTML = 'В корзину';
                }, 1500);
            }

            showToast(`${name} добавлен в корзину`, 'success');
        });
    });

    // ---- Modal logic ----
    const openCart = () => {
        vibrate('light');
        overlay.classList.add('active');
        document.body.style.overflow = 'hidden'; // Prevent background scrolling
    };
    
    const closeCart = () => {
        vibrate('light');
        overlay.classList.remove('active');
        document.body.style.overflow = '';
    };

    if (toggleBtn) toggleBtn.addEventListener('click', openCart);
    if (floatToggleBtn) floatToggleBtn.addEventListener('click', openCart);
    if (closeBtn) closeBtn.addEventListener('click', closeCart);
    
    overlay.addEventListener('click', (e) => {
        if (e.target === overlay) closeCart();
    });

    // Pre-fill fields if TWA is active
    if (twa && twa.initDataUnsafe && twa.initDataUnsafe.user) {
        document.getElementById('customer-name').value = twa.initDataUnsafe.user.first_name || '';
    }

    // ---- Checkout ----
    checkoutForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        
        const items = Object.values(cart).map(i => ({
            menu_item: parseInt(i.id),
            quantity: i.qty
        }));

        if (items.length === 0) {
            showToast('Корзина пуста!', 'error');
            vibrate('error');
            return;
        }

        const name = document.getElementById('customer-name').value;
        const phone = document.getElementById('customer-phone').value;
        const address = document.getElementById('delivery-address').value;

        const btnSubmit = document.getElementById('btn-submit-order');
        const originalHTML = btnSubmit.innerHTML;
        btnSubmit.innerHTML = '<span class="spinner" style="display:inline-block; animation: spin 1s linear infinite;">⏳</span> Отправка...';
        btnSubmit.disabled = true;

        try {
            const telegramId = (twa && twa.initDataUnsafe && twa.initDataUnsafe.user) 
                ? twa.initDataUnsafe.user.id 
                : parseInt(phone.replace(/\D/g, '').slice(-9)) || Date.now();
            
            const custRes = await fetch(window.API_BASE + 'customers/get_or_create/', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    restaurant: window.RESTO_ID,
                    telegram_id: telegramId,
                    full_name: name,
                    phone: phone
                })
            });
            const customer = await custRes.json();

            const orderRes = await fetch(window.API_BASE + 'orders/create_with_items/', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    restaurant: window.RESTO_ID,
                    customer: customer.id,
                    order_type: address ? 'delivery' : 'pickup',
                    delivery_address: address,
                    items: items
                })
            });

            if (orderRes.ok) {
                const orderData = await orderRes.json();
                cart = {};
                localStorage.removeItem('cart');
                updateCartUI(false); // don't animate to 0
                closeCart();
                checkoutForm.reset();
                
                vibrate('success');
                let successMsg = 'Заказ успешно оформлен! 🎉';
                
                if (twa) {
                    twa.showAlert(successMsg, () => {
                        if (orderData.payment_url) {
                            twa.openLink(orderData.payment_url);
                        }
                        twa.close();
                    });
                } else {
                    if (orderData.payment_url) {
                        successMsg += '\n\nНажмите ОК чтобы перейти к оплате.';
                        if (confirm(successMsg)) {
                            window.location.href = orderData.payment_url;
                        }
                    } else {
                        showToast(successMsg, 'success');
                    }
                }
            } else {
                vibrate('error');
                showToast('Ошибка при оформлении заказа.', 'error');
            }
        } catch (err) {
            console.error(err);
            vibrate('error');
            showToast('Сетевая ошибка. Попробуйте позже.', 'error');
        } finally {
            btnSubmit.innerHTML = originalHTML;
            btnSubmit.disabled = false;
        }
    });

    // ---- Smooth scroll for anchor links ----
    document.querySelectorAll('a[href^="#"]').forEach(link => {
        link.addEventListener('click', (e) => {
            e.preventDefault();
            const target = document.querySelector(link.getAttribute('href'));
            if (target) {
                const headerOffset = 80;
                const elementPosition = target.getBoundingClientRect().top;
                const offsetPosition = elementPosition + window.pageYOffset - headerOffset;
                
                window.scrollTo({
                    top: offsetPosition,
                    behavior: "smooth"
                });
            }
        });
    });

    // Init
    updateCartUI(false);
    
    // Initial reveal check
    setTimeout(() => {
        document.querySelectorAll('.menu-card, .reveal').forEach(el => {
            if (el.getBoundingClientRect().top < window.innerHeight) {
                el.classList.add('visible');
            }
        });
    }, 100);
});
