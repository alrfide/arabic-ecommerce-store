# متجر إلكتروني عربي خفيف | Arabic Mini E-Commerce Store

متجر إلكتروني عربي RTL كامل في ملف Python واحد، بلا أي مكتبات خارجية
(`http.server` + `sqlite3`)، يعمل دون إنترنت على أي جهاز.

A complete Arabic RTL mini e-commerce store in one Python file, standard
library only, runs offline anywhere.

## المزايا | Features

- كتالوج منتجات بالتصنيفات والأسعار والمخزون، واجهة عربية داكنة RTL
- إتمام طلب ذري: فحص مخزون + خصم + إنشاء طلب في transaction واحدة،
  فلا يُباع ما لا يوجد ولا يُخصم جزئياً عند فشل أي بند
- دورة حالة الطلب: جديد ← مؤكد ← مشحون ← مُسلّم، والإلغاء يعيد المخزون
- حسابات `Decimal` دقيقة للمال، وحماية HTML escaping
- JSON API كاملة بجانب الواجهة

## التشغيل | Run

```bash
python3 src/store.py            # http://localhost:8000
PORT=9000 STORE_DB=my.db python3 src/store.py
```

## API

| الطلب | الوصف |
|---|---|
| `GET /api/products?category=` | المنتجات |
| `POST /api/products` | إضافة منتج `{name, price, stock, category}` |
| `POST /api/checkout` | طلب `{customer, phone, items:[{product_id, qty}]}` |
| `POST /api/orders/status` | تغيير حالة `{order_id, status}` |
| `GET /api/summary` | ملخص الطلبات والإيراد |

## الاختبارات | Tests

```bash
python3 -m unittest discover -s tests -v   # 6 tests
```

## حدود صريحة وتوسعات مدفوعة | Limits & paid extensions

هذا نموذج عرض لمتجر واحد بلا دفع إلكتروني ولا حسابات عملاء ولا صور منتجات.
توسعات عند الطلب: بوابة دفع، تأكيد طلب واتساب، كوبونات خصم، لوحة إدارة
كاملة، تعدد بائعين، ونشر سحابي. للتواصل: github.com/alrfide

MIT License © 2026 Abdulaleem Al-Rofaid
