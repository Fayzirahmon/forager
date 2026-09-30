# EDA summary

- Users: **206,209** | Orders with products: **3,346,083** | Order lines: **33,819,106** | Products bought at least once: **49,685** of 49,688
- Orders per user: min 3, median 10, max 100 (the hidden Kaggle 'test' order has no products, so this is orders-with-products; a '< 3 baskets' filter removes nobody)
- First-order basket size: mean 10.1, median 8; later orders: mean 10.1, median 8
  - First orders with > 1 items (usable at stage 1): 94.5%
  - First orders with > 2 items (usable at stage 2): 88.6%
  - First orders with > 3 items (usable at stage 3): 82.3%
  - First orders with > 4 items (usable at stage 4): 75.8%
- **Protocol first_order**: 59.4% of first-basket items are bought again later (these become 'repeat/habitual' labels; the rest 'explore')
- **Protocol masked_last**: 59.4% of last-basket items were bought before (repeat); the rest are explore
- Top-100 products = 23.1% of all purchases (why popularity is a strong baseline)
