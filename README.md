# Urban Bags — Complete E-commerce Website (Frontend + Backend)

Aam online stores ki tarah multi-page website: Home, Shop (filters/search), Product detail, Cart, Checkout,
Login/Register, My Account (order history), Wishlist, Track Order, Contact, About, FAQ, Shipping & Returns, 404 aur Admin panel.

**Koi package install nahi karna** — sirf Python 3 chahiye.

## Chalane ka tareeqa
```bash
cd urban-bags
python3 server.py          # Windows par:  python server.py
```
Browser mein kholein: **http://localhost:8000**
Admin panel: **http://localhost:8000/admin** — password server start hone par terminal mein dikhta hai
(aur `.admin_password` file mein save hota hai). Apna password rakhna ho: `ADMIN_PASSWORD=mypass python3 server.py`.
Doosra port: `PORT=5000 python3 server.py`.

## Pages
| URL | Kaam |
|---|---|
| `/` | Hero, categories, best sellers, reviews, about, newsletter |
| `/shop` | Saare bags + filters (style, colour, price), search, sorting. URL share ho sakta hai |
| `/product?id=1` | Detail, quantity, Add to Cart / Buy Now, wishlist, reviews, related bags |
| `/cart` | Quantity badlein, coupon lagayen, totals |
| `/checkout` | Delivery details + payment method (guest ya logged-in) |
| `/order-success` | Order confirmation |
| `/login` | Login / Register |
| `/account` | Profile aur order history |
| `/wishlist` | Saved bags |
| `/track` | Order number + phone se status timeline |
| `/contact` `/about` `/faq` `/shipping-returns` | Information pages |
| `/admin` | Orders ka status, product price/stock, customer messages |

## Coupons
`WELCOME10` = 10% off, `FREESHIP` = free shipping. (`server.py` ke `COUPONS` mein badal/add kar sakte hain.)
Shipping: Rs. 250, aur Rs. 8,000 se upar free (`SHIPPING_FLAT`, `FREE_SHIPPING_OVER`).

## Project structure
```
urban-bags/
├── server.py            # Backend: API + pages + SQLite (urbanbags.db khud ban jata hai)
└── static/
    ├── *.html           # Har page ki apni file (index, shop, product, cart, checkout, ...)
    ├── style.css        # Base design
    ├── pages.css        # Pages ka design
    ├── js/common.js     # Har page par: header, footer, cart drawer, login/cart/wishlist helpers
    ├── js/<page>.js     # Har page ka apna JS (shop.js, product.js, cart.js, ...)
    └── images/          # hero.jpg, products/*.jpg, categories/<style>.jpg
```
Naya page banane ke liye: koi HTML file copy karein, `<script src="/js/common.js">` rakhein, aur apna `<script src="/js/xyz.js">` jorein.
`/about` jaise clean URLs khud kaam karte hain (`about.html` → `/about`).

## Product photos
Site ab aapki bheji hui photos use karti hai (`static/images/products/`). Har photo ko pehle square (800×800 ya 640×640) bana diya gaya hai taake poora bag nazar aaye.

| Cheez | Kahan hai |
|---|---|
| Product ki photo | `static/images/products/<naam>.jpg` — jo naam database mein `image` column mein likha hai (jaise `croc-top-handle.jpg`) |
| Category ki photo | `static/images/categories/<backpack\|handbag\|shoulder\|crossbody\|tote>.jpg` |
| Homepage banner | `static/images/hero.jpg` |

**Kisi product ki photo badalna:** bas nayi photo ko `static/images/products/<product id>.jpg` naam se rakh dein (id Admin panel ki Products tab mein dikhti hai). Ye id wali file hamesha pehle dekhi jati hai. Refresh (Ctrl+F5) par nayi photo aa jati hai; hata denge to purani wapas aa jati hai.

**Photos ka size:** bheji gayi zyada tar photos bohat chhoti thi (150–200px), isliye wo thodi dhundli nazar aa sakti hain. Behtar result ke liye kam az kam 800×800 ki saaf photos use karein.

## Naya product add karna
Admin panel se abhi sirf price aur stock badalte hain. Naya product add karne ke liye photo ko `static/images/products/` mein rakhein, phir (server band kar ke) ye command chalayein:
```bash
python3 -c "import sqlite3;c=sqlite3.connect('urbanbags.db');c.execute('INSERT INTO products(name,style,price,color,badge,description,bestseller,stock,image) VALUES(?,?,?,?,?,?,?,?,?)',('Product Name','handbag',4999,'black','New','Short description',0,20,'myphoto.jpg'));c.commit()"
```
`style` ki values: `backpack`, `handbag`, `shoulder`, `crossbody`, `tote`. `color`: black, white, red, blue, grey, beige, cream, tan, olive, pink, brown, green ya `multi`.

## Security (jo already hai)
- Passwords PBKDF2 se hash hote hain; login/admin/order par rate limiting hai.
- Cart ki price hamesha database se li jati hai (browser se nahi); stock order ke waqt atomic check hota hai.
- Order track karne ke liye order number + phone dono chahiye.
- Admin password ke bina admin API nahi chalti.

## Live karne se pehle (zaroori)
1. **Sample cheezein badlein:** products ki **prices aur stock sample hain** (Admin panel mein badlein). Homepage ke **customer reviews** aur About page ke numbers (**10,000+ happy carriers, 4.8★**) sirf placeholder hain — unhe apne asli reviews/numbers se badal dein ya hata dein.
2. **Photos ka haq:** kuch photos par dusre brands ke logo/naam nazar aate hain (jaise KF, SPORT, Komolls, aur luxury-brand jaisa design). Apne store par bechne ke liye apni khud ki ya licensed photos use karein, warna copyright/trademark ka masla ho sakta hai.
3. **Payment:** Easypaisa/JazzCash/Card abhi sirf order mein record hota hai — paisa charge nahi hota; team payment details alag se bhejti hai. Online payments ke liye gateway integrate karna hoga.
4. **HTTPS aur hosting:** server ko Caddy/nginx ke peeche chalayein (HTTPS ke saath). Ye built-in Python server chhote/medium store ke liye hai; bohat zyada traffic par Flask/Django/Node par port karna behtar hoga.
5. **Email/SMS notifications** abhi nahi hain (order aane par aap Admin panel mein dekhte hain).
6. `.admin_password` aur `urbanbags.db` ka regular backup rakhein; inhe kabhi public na karein.
7. Footer mein contact details (email, phone, address) apni asli details se badal lein.
