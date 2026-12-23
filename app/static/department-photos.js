'use strict';
// Written by scripts/fetch_department_photos.py. Department photos from Wikimedia Commons;
// authors and licences are listed in /static/img/departments/credits.html.
const DEPARTMENT_PHOTOS = {
  "produce": {
    "src": "/static/img/departments/produce.jpg",
    "credit": "\"Onions Veg Stall Ooty Market Nilgiris Aug25 A7CR 07102.jpg\" by Timothy A. Gonsalves, CC BY-SA 4.0, via Wikimedia Commons"
  },
  "dairy eggs": {
    "src": "/static/img/departments/dairy-eggs.jpg",
    "credit": "\"McD-Bacon-Egg-Cheese-McGriddle.jpg\" by Evan-Amos, Public domain, via Wikimedia Commons"
  },
  "bakery": {
    "src": "/static/img/departments/bakery.jpg",
    "credit": "\"Sliced Wheat Bread National Bakery Ooty Aug25 A7CR 07148.jpg\" by Timothy A. Gonsalves, CC BY-SA 4.0, via Wikimedia Commons"
  },
  "meat seafood": {
    "src": "/static/img/departments/meat-seafood.jpg",
    "credit": "\"Sandwiches Vienna.jpg\" by Jebulon, CC0, via Wikimedia Commons"
  },
  "beverages": {
    "src": "/static/img/departments/beverages.jpg",
    "credit": "\"Orbitz Bottle.jpg\" by Candeadly, CC BY 4.0, via Wikimedia Commons"
  },
  "snacks": {
    "src": "/static/img/departments/snacks.jpg",
    "credit": "\"Amsterdam snack wagon.jpg\" by Ianare, CC BY-SA 3.0, via Wikimedia Commons"
  },
  "frozen": {
    "src": "/static/img/departments/frozen.jpg",
    "credit": "\"Frozen peas.JPG\" by Photo by and (c) 2007 Jina Lee, CC BY-SA 3.0, via Wikimedia Commons"
  },
  "pantry": {
    "src": "/static/img/departments/pantry.jpg",
    "credit": "\"Mercado Municipal (São Paulo) 16.jpg\" by Wilfredo Rodríguez (Wilfredor), CC BY-SA 4.0, via Wikimedia Commons"
  },
  "canned goods": {
    "src": "/static/img/departments/canned-goods.jpg",
    "credit": "\"Feuerwehrauto von Günthermann - tin toy (um 1950).jpg\" by Lothar Spurzem, CC BY-SA 2.0 de, via Wikimedia Commons"
  },
  "dry goods pasta": {
    "src": "/static/img/departments/dry-goods-pasta.jpg",
    "credit": "\"Egyptian food Koshary.jpg\" by Dina Said, CC BY-SA 4.0, via Wikimedia Commons"
  },
  "breakfast": {
    "src": "/static/img/departments/breakfast.jpg",
    "credit": "\"(a glass of orange juice with a banana, a round waffle, a bowl of chocolate breakfast cereal with milk).jpg\" by David Adam Kess, CC BY-SA 4.0, via Wikimedia Commons"
  },
  "deli": {
    "src": "/static/img/departments/deli.jpg",
    "credit": "\"Cold cuts.jpg\" by مانفی, CC BY-SA 4.0, via Wikimedia Commons"
  },
  "alcohol": {
    "src": "/static/img/departments/alcohol.jpg",
    "credit": "\"Beer bottles 2018 G1.jpg\" by George Chernilevsky, Public domain, via Wikimedia Commons"
  },
  "household": {
    "src": "/static/img/departments/household.jpg",
    "credit": "\"Duisburg, Landschaftspark Duisburg-Nord, Hochofen 5, Halle -- 2024 -- 4164 (kreativ 4).jpg\" by Dietmar Rabich, CC BY-SA 4.0, via Wikimedia Commons"
  }
};
