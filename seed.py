import os
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from core.models import Restaurant, Category, MenuItem

rest, _ = Restaurant.objects.get_or_create(id=1, defaults={
    "name": "Oasis Kitchen", 
    "language": "ru", 
    "currency": "UZS",
    "welcome_text": "Свежие ингредиенты, авторские рецепты и доставка за 30 минут!"
})

rest.welcome_text = "Свежие ингредиенты, авторские рецепты и доставка за 30 минут!"
rest.name = "Oasis Kitchen"
rest.save()

# Clear old data
Category.objects.filter(restaurant=rest).delete()

# Categories
cat_hot = Category.objects.create(restaurant=rest, name="🔥 Горячие блюда", order=1)
cat_fast = Category.objects.create(restaurant=rest, name="🍔 Фастфуд", order=2)
cat_sushi = Category.objects.create(restaurant=rest, name="🍣 Роллы и суши", order=3)
cat_salad = Category.objects.create(restaurant=rest, name="🥗 Салаты", order=4)

# Hot dishes
MenuItem.objects.create(
    restaurant=rest, category=cat_hot, name="Плов по-узбекски", 
    description="Ароматный плов с нежной бараниной, морковью зирвак и нутом. Готовится в казане на открытом огне по традиционному рецепту.",
    price=55000,
    photo="menu_items/plov.png"
)

MenuItem.objects.create(
    restaurant=rest, category=cat_hot, name="Лагман домашний", 
    description="Наваристый суп с домашней лапшой, говядиной и овощами. Подается с зеленью и острым соусом.",
    price=42000,
    photo="menu_items/lagman.png"
)

# Reuse pizza image for shashlik since we couldn't generate it
MenuItem.objects.create(
    restaurant=rest, category=cat_hot, name="Шашлык из баранины", 
    description="Маринованная баранина на углях с луком, томатами и свежей зеленью. Подается с лепешкой.",
    price=68000,
    photo="menu_items/pizza_promo_1784391904904.png"
)

# Fastfood
MenuItem.objects.create(
    restaurant=rest, category=cat_fast, name="Двойной Чизбургер", 
    description="Две сочные котлеты из мраморной говядины, двойной чеддер, свежие овощи и фирменный соус.",
    price=45000,
    photo="menu_items/burger_promo_1784391912804.png"
)

MenuItem.objects.create(
    restaurant=rest, category=cat_fast, name="Пицца Пепперони XL", 
    description="40 см итальянского счастья! Тонкое тесто, пикантная пепперони, моцарелла и томатный соус.",
    price=89000,
    photo="menu_items/pizza_promo_1784391904904.png"
)

# Sushi
MenuItem.objects.create(
    restaurant=rest, category=cat_sushi, name="Сет «Филадельфия»", 
    description="16 шт. Премиальные роллы с лососем, сливочным сыром и авокадо. Хит продаж!",
    price=120000,
    photo="menu_items/sushi_promo_1784391921014.png"
)

MenuItem.objects.create(
    restaurant=rest, category=cat_sushi, name="Ролл «Дракон»", 
    description="8 шт. Темпурный ролл с угрём, авокадо и соусом унаги. Авторский рецепт шефа.",
    price=75000,
    photo="menu_items/sushi_promo_1784391921014.png"
)

# Salads
MenuItem.objects.create(
    restaurant=rest, category=cat_salad, name="Цезарь с курицей", 
    description="Романо, куриная грудка гриль, пармезан, хрустящие крутоны и классический соус Цезарь.",
    price=40000,
    photo="menu_items/salad_promo_1784391930239.png"
)

MenuItem.objects.create(
    restaurant=rest, category=cat_salad, name="Витаминный микс", 
    description="Свежие сезонные овощи, авокадо, кедровые орешки и медово-горчичная заправка.",
    price=35000,
    photo="menu_items/salad_promo_1784391930239.png"
)

print(f"Seeded {MenuItem.objects.filter(restaurant=rest).count()} menu items for '{rest.name}'")
