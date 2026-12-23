'use strict';
// Line icons for product types. Drawn for this project on a 24 x 24 grid (stroke icons, no fills),
// so every card shows what kind of product it is without claiming to show the real packaging.
// Picking order: a word in the product name, then the aisle, then the department.

const ICONS = {
  apple: '<path d="M12 7.6c-1.6-1.3-4.6-1.5-6.1.6-1.6 2.2-1.3 6.2.6 9.1 1.6 2.4 3.6 3.4 5.5 2.4 1.9 1 3.9 0 5.5-2.4 1.9-2.9 2.2-6.9.6-9.1-1.5-2.1-4.5-1.9-6.1-.6z"/><path d="M12 7.6c0-1.9.6-3.4 1.8-4.4"/><path d="M13.2 5.4c1.4-1.5 3.3-1.6 4.4-1.1-.4 1.5-2.2 2.4-4.4 1.1z"/>',
  banana: '<path d="M5.2 5.5c-1.1 6.6 2.6 13.2 9.4 13.6 2.3.1 4.2-.7 5.2-1.9-3.6.3-6.6-1.1-8.4-3.8-1.6-2.4-2.3-5.1-2.2-7.9"/><path d="M5.2 5.5 4.8 3.6h3.6l.8 2.3"/><path d="M5.2 5.5c1.3 3.4 3.3 6.2 6.1 8.1"/>',
  berry: '<path d="M12 8.2c-3.2-1.6-7.2.2-7.2 3.6 0 4.2 4.2 8.3 7.2 9.4 3-1.1 7.2-5.2 7.2-9.4 0-3.4-4-5.2-7.2-3.6z"/><path d="M8.6 5.4 12 8.2l3.4-2.8M12 8.2V3.6"/><path d="M9.4 12.2h.01M14.6 12.2h.01M12 14.8h.01M10 17.2h.01M14 17.2h.01" stroke-width="2.2"/>',
  citrus: '<circle cx="12" cy="12" r="8.2"/><circle cx="12" cy="12" r="5.4"/><path d="M12 6.6v10.8M6.6 12h10.8M8.2 8.2l7.6 7.6M15.8 8.2l-7.6 7.6"/>',
  avocado: '<path d="M12 3c-3.1 0-4.6 3.6-5.6 7.2-1 3.6-1.5 6.1 0 8.5 1.3 2 3.5 2.6 5.6 2.6s4.3-.6 5.6-2.6c1.5-2.4 1-4.9 0-8.5C16.6 6.6 15.1 3 12 3z"/><circle cx="12" cy="15" r="3"/>',
  grape: '<circle cx="9" cy="9.6" r="2.4"/><circle cx="15" cy="9.6" r="2.4"/><circle cx="12" cy="13.6" r="2.4"/><circle cx="9" cy="17.4" r="2.4"/><circle cx="15" cy="17.4" r="2.4"/><path d="M12 7.2V3.4M12 4.6c1.2-1.3 3-1.5 4.4-.9"/>',
  leaf: '<path d="M5 19C5 10.2 10.2 5 19 5c0 8.8-5.2 14-14 14z"/><path d="M5 19 14.5 9.5M9.4 14.6h4M11.8 12.2V8.4"/>',
  carrot: '<path d="M15.6 8.4c-1.6-1.6-4.2-1.6-5.8 0L3.8 20.2l11.8-6c1.6-1.6 1.6-4.2 0-5.8z"/><path d="m15.6 8.4 3.4-3.4M15.6 8.4l.6-4.6M15.6 8.4l4.6-.6"/><path d="m8.2 13.6 1.6 1.6M6.2 16.8l1.4 1.4"/>',
  onion: '<path d="M12 3.4c0 3.2-6.4 5.2-6.4 10.4a6.4 6.4 0 0 0 12.8 0c0-5.2-6.4-7.2-6.4-10.4z"/><path d="M12 8.4c-1.9 2.2-2.5 5.3-1.9 11.6M12 8.4c1.9 2.2 2.5 5.3 1.9 11.6"/>',
  herb: '<path d="M12 21V9"/><path d="M12 13c-3.6 0-5.6-2-5.6-5 3.6 0 5.6 2 5.6 5zM12 11c3.6 0 5.6-2 5.6-5-3.6 0-5.6 2-5.6 5zM12 9c-1.6-1.2-1.9-3.4-.6-5.6 1.6 1.2 1.9 3.4.6 5.6z"/>',
  milk: '<path d="M8 8.4 10 4.2h4l2 4.2V20a1 1 0 0 1-1 1H9a1 1 0 0 1-1-1z"/><path d="M8 8.4h8M10 4.2V2.6h4v1.6"/><path d="M10.4 12.4h3.2v4h-3.2z"/>',
  egg: '<path d="M12 3c-3.4 0-6 5.3-6 9.8a6 6 0 0 0 12 0C18 8.3 15.4 3 12 3z"/><path d="M9.2 13.2c0 1.6 1 2.8 2.4 3.2"/>',
  cheese: '<path d="M3 14.2 14 7l7 4v7.4H3z"/><path d="M3 14.2h18"/><circle cx="8.6" cy="16.4" r=".9"/><circle cx="15" cy="16.2" r="1.1"/><circle cx="15.4" cy="10.6" r=".7"/>',
  yogurt: '<path d="M5.6 7.6h12.8L17 20a1 1 0 0 1-1 .9H8a1 1 0 0 1-1-.9z"/><path d="M5 4.6h14v3H5z"/><path d="M6.6 12.4h10.8"/>',
  butter: '<path d="M3.6 10.4 7.8 7h12.6v7.2L16.2 17.6H3.6z"/><path d="M3.6 10.4h12.6v7.2M16.2 10.4 20.4 7"/>',
  bread: '<path d="M4.2 10.2A4.2 4.2 0 0 1 8.4 6h7.2a4.2 4.2 0 0 1 2.2 7.8V19a1 1 0 0 1-1 1H7.2a1 1 0 0 1-1-1v-5.2a4.2 4.2 0 0 1-2-3.6z"/><path d="m10 9.4-1 2.2M14.4 9.4l-1 2.2"/>',
  cake: '<path d="M5 12.2h14V20H5z"/><path d="M5 15.4c1.2 1 2.3 1 3.5 0s2.3-1 3.5 0 2.3 1 3.5 0 2.3-1 3.5 0"/><path d="M12 12.2V8.4M12 6.6c-.8-.6-.8-1.6 0-3 .8 1.4.8 2.4 0 3z"/>',
  meat: '<path d="M4.4 11.6c0-4 3.6-6.6 8-6.6 4.6 0 7.2 2.6 7.2 6 0 2.6-1.4 3.6-1.4 5.4 0 1.8-1.6 3.2-4 3.2-3 0-3.4-2-5.4-2.4-2.6-.5-4.4-2-4.4-5.6z"/><circle cx="14.2" cy="10.4" r="2"/><path d="M7.4 9.4c.8-1.2 2-1.8 3.4-2"/>',
  fish: '<path d="M2.6 12c2.8-3.8 8.4-5.4 12.6-2.4l4.4-3.2v11.2l-4.4-3.2C11 17.4 5.4 15.8 2.6 12z"/><path d="M7.4 11.2h.01" stroke-width="2.2"/><path d="M11.2 9.4c.6 1.6.6 3.6 0 5.2"/>',
  bottle: '<path d="M10 2.6h4v2.8l1.6 2.6V20a1.4 1.4 0 0 1-1.4 1.4H9.8A1.4 1.4 0 0 1 8.4 20V8l1.6-2.6z"/><path d="M8.4 11h7.2M8.4 16.2h7.2"/>',
  can: '<rect x="6.8" y="3.6" width="10.4" height="16.8" rx="2"/><path d="M6.8 7.6h10.4M6.8 16.4h10.4"/>',
  coffee: '<path d="M4.8 9h11.4v4.8a5 5 0 0 1-5 5h-1.4a5 5 0 0 1-5-5z"/><path d="M16.2 10h1.4a2.6 2.6 0 0 1 0 5.2h-1.4"/><path d="M8 3.4c0 1.4 1 1.6 1 3M11.6 3.4c0 1.4 1 1.6 1 3"/><path d="M4 21h13"/>',
  wine: '<path d="M7.8 3h8.4l-.5 5.2a3.7 3.7 0 0 1-7.4 0z"/><path d="M8 6.6h8M12 12v8.4M8.6 20.8h6.8"/>',
  beer: '<path d="M5.6 8h9.6v11.2a1.8 1.8 0 0 1-1.8 1.8h-6a1.8 1.8 0 0 1-1.8-1.8z"/><path d="M15.2 10.4h1.8a2 2 0 0 1 2 2v2.8a2 2 0 0 1-2 2h-1.8"/><path d="M5.6 8c-.4-2.2 1.4-3.6 3.4-2.8 1-1.6 3.8-1.8 5 0 1.4-.2 1.8 1.6 1.2 2.8"/><path d="M9 11.6v6M12 11.6v6"/>',
  cookie: '<circle cx="12" cy="12" r="8.4"/><path d="M9 9h.01M14.4 8.4h.01M15.4 13.6h.01M9.6 14.6h.01M12 11.8h.01" stroke-width="2.2"/>',
  chips: '<path d="M6.4 3.6h11.2l-1 3.2 1 5.2-1 5.2 1 3.2H6.4l1-3.2-1-5.2 1-5.2z"/><path d="M9.6 10.4c1.6-1 3.2-1 4.8 0M9.6 13.6c1.6 1 3.2 1 4.8 0"/>',
  chocolate: '<rect x="6" y="3" width="12" height="18" rx="1.2"/><path d="M6 9h12M6 15h12M12 3v18"/>',
  nut: '<path d="M4.8 10.4c0-3.2 3.2-5.4 7.2-5.4s7.2 2.2 7.2 5.4z"/><path d="M12 5V2.8"/><path d="M6.4 10.4c0 5 2.6 9.2 5.6 10.4 3-1.2 5.6-5.4 5.6-10.4"/>',
  icecream: '<path d="m8 11.2 4 9.8 4-9.8"/><path d="M7 11.2a5 5 0 1 1 10 0z"/><path d="M9.8 14.6h4.4"/>',
  frozen: '<path d="M12 3v18M4.2 7.5l15.6 9M4.2 16.5l15.6-9"/><path d="m9.6 4.4 2.4 2.2 2.4-2.2M9.6 19.6l2.4-2.2 2.4 2.2M3.8 10.6l3.2.8-1 3M20.2 13.4l-3.2-.8 1-3M5.8 7l-.6 3.2M18.2 17l.6-3.2"/>',
  pizza: '<path d="M4 6.4c5.2-2.6 10.8-2.6 16 0L12 21z"/><path d="M5.4 9.4c4.4-1.8 8.8-1.8 13.2 0"/><path d="M10 11.8h.01M13.6 13h.01M11.8 15.8h.01" stroke-width="2.2"/>',
  jar: '<path d="M7.6 3h8.8v3H7.6z"/><path d="M7 6h10a1 1 0 0 1 1 1v12a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2V7a1 1 0 0 1 1-1z"/><path d="M6 11h12M6 16.4h12"/>',
  shaker: '<path d="M7.6 9.6h8.8V20a1 1 0 0 1-1 1H8.6a1 1 0 0 1-1-1z"/><path d="M8.2 9.6V7.4a3.8 3.8 0 0 1 7.6 0v2.2"/><path d="M10.6 5.6h.01M13.4 5.6h.01M12 4.4h.01" stroke-width="1.8"/>',
  grain: '<path d="M12 21V7.4"/><path d="M12 7.4c-1.8-1-2.3-2.9-1.7-4.6 1.8.9 2.3 2.8 1.7 4.6zM12 7.4c1.8-1 2.3-2.9 1.7-4.6-1.8.9-2.3 2.8-1.7 4.6zM12 11.6c-2.4 0-4-1.4-4.2-3.6 2.4 0 4 1.4 4.2 3.6zM12 11.6c2.4 0 4-1.4 4.2-3.6-2.4 0-4 1.4-4.2 3.6zM12 15.8c-2.4 0-4-1.4-4.2-3.6 2.4 0 4 1.4 4.2 3.6zM12 15.8c2.4 0 4-1.4 4.2-3.6-2.4 0-4 1.4-4.2 3.6z"/>',
  bowl: '<path d="M3.4 11h17.2a8.6 8.6 0 0 1-17.2 0z"/><path d="M8.6 20.4h6.8"/><path d="M8.4 7.8c0-1.2 1-1.4 1-2.6M12 7.8c0-1.2 1-1.4 1-2.6M15.6 7.8c0-1.2 1-1.4 1-2.6"/>',
  spray: '<path d="M8.6 9.6h6.2l1.2 3V20a1 1 0 0 1-1 1H8.4a1 1 0 0 1-1-1v-7.4z"/><path d="M10 9.6V6.4h4.2M14.2 6.4l3.4-2v4l-3.4-2z"/><path d="M20 4.6h.01M20.4 7.2h.01" stroke-width="1.8"/>',
  roll: '<path d="M9 5h8.6a3 7 0 0 1 0 14H9"/><ellipse cx="9" cy="12" rx="3" ry="7"/><ellipse cx="9" cy="12" rx="1" ry="2.2"/>',
  box: '<path d="M3.6 7.6 12 3.4l8.4 4.2v8.8L12 20.6l-8.4-4.2z"/><path d="M3.6 7.6 12 11.8l8.4-4.2M12 11.8v8.8"/>',
  babybottle: '<path d="M10.6 2.8c0-.9 2.8-.9 2.8 0l.6 2.8h-4z"/><path d="M8.6 5.6h6.8v2H8.6z"/><rect x="8" y="7.6" width="8" height="13.4" rx="2"/><path d="M8 12h3M8 15.2h3M8 18.4h3"/>',
  paw: '<path d="M12 12c-3 0-5.2 3.4-5.2 5.6 0 1.5 1 2.6 2.6 2.6 1 0 1.6-.6 2.6-.6s1.6.6 2.6.6c1.6 0 2.6-1.1 2.6-2.6 0-2.2-2.2-5.6-5.2-5.6z"/><circle cx="5.8" cy="10.4" r="1.6"/><circle cx="9.4" cy="6.4" r="1.6"/><circle cx="14.6" cy="6.4" r="1.6"/><circle cx="18.2" cy="10.4" r="1.6"/>',
  pump: '<path d="M7.6 10.4h8.8V20a1 1 0 0 1-1 1H8.6a1 1 0 0 1-1-1z"/><path d="M10.4 10.4V7.6h3.2v2.8M12 7.6V4.4h4.4v1.6"/><path d="M10 14.4h4"/>',
  pill: '<rect x="3" y="9" width="18" height="6" rx="3" transform="rotate(-45 12 12)"/><path d="m9.9 9.9 4.2 4.2"/>',
  pasta: '<path d="M4.4 13.4 10 4.6h4.2l-5.6 8.8z"/><path d="M10 19.4l5.6-8.8h4.2l-5.6 8.8z"/><path d="M7.6 10.4l2.2-3.4M10.8 16.4l2.2-3.4M13.4 16.4l2.2-3.4"/>',
  sandwich: '<path d="M3.4 9.4 12 4.6l8.6 4.8z"/><path d="M3.4 12.6c2 1 3.6-.8 5.6.2s3.6-1.2 5.6-.2 3.6-1 6 0"/><path d="M3.4 15.8h17.2v2.4a1 1 0 0 1-1 1H4.4a1 1 0 0 1-1-1z"/>',
  baking: '<path d="M7.4 6.4 6 9.4V20a1 1 0 0 0 1 1h10a1 1 0 0 0 1-1V9.4l-1.4-3"/><path d="M7.4 6.4h9.2M8 6.4 7 3.4h10l-1 3"/><path d="M12 18.4v-5.6M12 14.6c-1.4 0-2.3-.8-2.3-2.1 1.4 0 2.3.8 2.3 2.1zM12 14.6c1.4 0 2.3-.8 2.3-2.1-1.4 0-2.3.8-2.3 2.1z"/>',
  honey: '<path d="M7 8.4h10v10.4a2.2 2.2 0 0 1-2.2 2.2H9.2A2.2 2.2 0 0 1 7 18.8z"/><path d="M8.4 8.4V6.2h7.2v2.2M9.4 6.2V3.6h5.2v2.6"/><path d="M10 13.6l2-1.2 2 1.2v2.4l-2 1.2-2-1.2z"/>',
  trash: '<path d="M4.5 7h15M9.5 7V4.6h5V7M6.6 7l.9 12.4a1 1 0 0 0 1 .9h7a1 1 0 0 0 1-.9L17.4 7M10.2 10.6v6M13.8 10.6v6"/>',
  basket: '<path d="M4 10.2h16l-1.6 9.2a1.6 1.6 0 0 1-1.6 1.4H7.2a1.6 1.6 0 0 1-1.6-1.4z"/><path d="m8 10.2 4-6.2 4 6.2M9.6 14v3.4M14.4 14v3.4"/>',
};

// Product-name words that beat the aisle (checked in order, first match wins).
const NAME_ICONS = [
  [/banana/, 'banana'], [/avocado/, 'avocado'], [/strawberr|raspberr|blueberr|blackberr|cherr/, 'berry'],
  [/lemon|lime\b|limes|orange|clementine|mandarin|grapefruit|citrus/, 'citrus'], [/grape\b|grapes/, 'grape'],
  [/apple(?!sauce)|pear\b|pears|peach|nectarine|plum\b/, 'apple'], [/carrot/, 'carrot'],
  [/onion|garlic|shallot|leek/, 'onion'], [/spinach|lettuce|kale|arugula|salad|romaine|cabbage|broccoli|celery|cucumber|zucchini/, 'leaf'],
  [/\begg|eggs\b/, 'egg'], [/milk(?! chocolate)|half and half|creamer/, 'milk'], [/yogurt|yoghurt|kefir/, 'yogurt'],
  [/cheese|cheddar|mozzarella|parmesan|brie/, 'cheese'], [/butter(?!milk| cookie)/, 'butter'],
  [/bread|bagel|baguette|bun\b|buns|roll\b|rolls|tortilla|muffin|croissant/, 'bread'],
  [/chicken|turkey|beef|pork|steak|bacon|sausage|ham\b|meatball/, 'meat'], [/salmon|tuna|shrimp|fish|cod\b|tilapia/, 'fish'],
  [/pizza/, 'pizza'], [/ice cream|gelato|popsicle|frozen yogurt/, 'icecream'], [/coffee|espresso/, 'coffee'], [/\btea\b/, 'coffee'],
  [/chocolate/, 'chocolate'], [/cookie|biscuit/, 'cookie'], [/chips|crisps|pretzel/, 'chips'],
  [/pasta|spaghetti|penne|macaroni|noodle|linguine|fettuccine/, 'pasta'], [/honey|syrup/, 'honey'],
  [/water|sparkling|seltzer|soda|juice|kombucha|lemonade/, 'bottle'], [/wine|champagne/, 'wine'], [/beer|ale\b|lager|cider/, 'beer'],
];

// Aisle -> icon. Every aisle in the catalogue is listed.
const AISLE_ICONS = {
  'fresh fruits': 'apple', 'fresh vegetables': 'carrot', 'fresh herbs': 'herb', 'packaged produce': 'leaf',
  'packaged vegetables fruits': 'leaf',
  milk: 'milk', 'soy lactosefree': 'milk', cream: 'milk', eggs: 'egg', butter: 'butter', yogurt: 'yogurt',
  'packaged cheese': 'cheese', 'specialty cheeses': 'cheese', 'other creams cheeses': 'cheese',
  'refrigerated pudding desserts': 'yogurt',
  bread: 'bread', 'buns rolls': 'bread', 'tortillas flat bread': 'bread', 'breakfast bakery': 'bread',
  'bakery desserts': 'cake',
  'hot dogs bacon sausage': 'meat', 'meat counter': 'meat', 'packaged meat': 'meat', 'packaged poultry': 'meat',
  'poultry counter': 'meat', 'packaged seafood': 'fish', 'seafood counter': 'fish',
  'water seltzer sparkling water': 'bottle', 'juice nectars': 'bottle', 'soft drinks': 'can',
  'energy sports drinks': 'can', refrigerated: 'bottle', coffee: 'coffee', tea: 'coffee', 'cocoa drink mixes': 'coffee',
  'beers coolers': 'beer', 'red wines': 'wine', 'white wines': 'wine', 'specialty wines champagnes': 'wine',
  spirits: 'wine',
  'candy chocolate': 'chocolate', 'chips pretzels': 'chips', 'cookies cakes': 'cookie', crackers: 'cookie',
  'energy granola bars': 'chocolate', 'fruit vegetable snacks': 'apple', 'ice cream toppings': 'icecream',
  'mint gum': 'chocolate', 'nuts seeds dried fruit': 'nut', 'popcorn jerky': 'chips', 'trail mix snack mix': 'nut',
  'canned fruit applesauce': 'can', 'canned jarred vegetables': 'can', 'canned meals beans': 'can',
  'canned meat seafood': 'can', 'soup broth bouillon': 'bowl',
  'dry pasta': 'pasta', 'fresh pasta': 'pasta', 'grains rice dried goods': 'grain', 'instant foods': 'bowl',
  'pasta sauce': 'jar',
  'baking ingredients': 'baking', 'baking supplies decor': 'baking', condiments: 'jar', 'doughs gelatins bake mixes': 'baking',
  'honeys syrups nectars': 'honey', 'marinades meat preparation': 'bottle', 'oils vinegars': 'bottle',
  'pickled goods olives': 'jar', 'preserved dips spreads': 'jar', 'salad dressing toppings': 'bottle',
  'spices seasonings': 'shaker', spreads: 'jar',
  cereal: 'bowl', granola: 'bowl', 'breakfast bars pastries': 'chocolate', 'hot cereal pancake mixes': 'bowl',
  'bulk dried fruits vegetables': 'nut', 'bulk grains rice dried goods': 'grain',
  'fresh dips tapenades': 'jar', 'lunch meat': 'sandwich', 'prepared meals': 'bowl', 'prepared soups salads': 'bowl',
  'tofu meat alternatives': 'leaf',
  'frozen appetizers sides': 'frozen', 'frozen breads doughs': 'frozen', 'frozen breakfast': 'frozen',
  'frozen dessert': 'icecream', 'frozen juice': 'frozen', 'frozen meals': 'frozen', 'frozen meat seafood': 'frozen',
  'frozen pizza': 'pizza', 'frozen produce': 'frozen', 'frozen vegan vegetarian': 'frozen', 'ice cream ice': 'icecream',
  'asian foods': 'bowl', 'indian foods': 'bowl', 'kosher foods': 'jar', 'latino foods': 'bowl',
  'baby accessories': 'babybottle', 'baby bath body care': 'pump', 'baby food formula': 'babybottle',
  'diapers wipes': 'babybottle',
  'cat food care': 'paw', 'dog food care': 'paw',
  'air fresheners candles': 'spray', 'cleaning products': 'spray', 'dish detergents': 'spray', 'food storage': 'box',
  'kitchen supplies': 'box', laundry: 'spray', 'more household': 'box', 'paper goods': 'roll',
  'plates bowls cups flatware': 'box', 'trash bags liners': 'box',
  'vitamins supplements': 'pill', 'cold flu allergy': 'pill', digestion: 'pill', 'muscles joints pain relief': 'pill',
  'first aid': 'pill', 'eye ear care': 'pill', 'protein meal replacements': 'can',
};

const DEPARTMENT_ICONS = {
  produce: 'leaf', 'dairy eggs': 'milk', bakery: 'bread', 'meat seafood': 'meat', beverages: 'bottle', snacks: 'cookie',
  frozen: 'frozen', pantry: 'jar', 'canned goods': 'can', 'dry goods pasta': 'pasta', breakfast: 'bowl', deli: 'sandwich',
  alcohol: 'wine', household: 'spray', 'personal care': 'pump', babies: 'babybottle', pets: 'paw', international: 'bowl',
  bulk: 'grain',
};

// One soft colour per department: [card background, icon colour].
const DEPARTMENT_TONES = {
  produce: ['#e7efdf', '#3f6b3a'], 'dairy eggs': ['#e5edf1', '#3e5f73'], bakery: ['#f3eadb', '#8a6232'],
  'meat seafood': ['#f3e3df', '#94473c'], beverages: ['#e1eeec', '#2f6b65'], snacks: ['#f5ead6', '#8f5f1c'],
  frozen: ['#e4ebf4', '#3d5b85'], pantry: ['#efe9de', '#6f5b3c'], 'canned goods': ['#ece6df', '#73563f'],
  'dry goods pasta': ['#f2ecd8', '#7c6620'], breakfast: ['#f4e8dc', '#8d5a2e'], deli: ['#f1e6e2', '#7d4a40'],
  alcohol: ['#efe3ea', '#7b3d5e'], household: ['#e9e8f1', '#4e4c7a'], 'personal care': ['#efe6f0', '#6b4a73'],
  babies: ['#e6ecf2', '#4b6684'], pets: ['#ede7dd', '#6d5537'], international: ['#f2e6d9', '#8a5630'],
  bulk: ['#eeead9', '#6c6330'],
};

function iconName(name = '', aisle = '', department = '') {
  const n = String(name).toLowerCase();
  const byAisle = AISLE_ICONS[String(aisle).toLowerCase()];
  const byName = (NAME_ICONS.find(([pattern]) => pattern.test(n)) || [])[1];
  // Fresh produce is told apart by name (banana, lemon, ...); everywhere else the aisle says more
  // ("Strawberry Yogurt" is a yogurt, not a strawberry).
  const first = String(department).toLowerCase() === 'produce' ? byName || byAisle : byAisle || byName;
  return first || DEPARTMENT_ICONS[String(department).toLowerCase()] || 'basket';
}

function iconSVG(icon, size = 24) {
  return `<svg class="icon" viewBox="0 0 24 24" width="${size}" height="${size}" fill="none" stroke="currentColor" `
    + `stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICONS[icon] || ICONS.basket}</svg>`;
}

// Fruit and vegetables get their own colour, so a produce shelf is not all one green.
const ICON_TONES = {
  banana: ['#f6efd4', '#86690f'], berry: ['#f6e3e1', '#a03a3a'], citrus: ['#f6edd3', '#93670f'],
  apple: ['#f5e4de', '#a0442e'], grape: ['#ece6f1', '#5d4680'], carrot: ['#f6e7d9', '#a2561f'],
  onion: ['#f1e8e3', '#7b5846'],
};

function tone(department = '', icon = '') {
  if (String(department).toLowerCase() === 'produce' && ICON_TONES[icon]) return ICON_TONES[icon];
  return DEPARTMENT_TONES[String(department).toLowerCase()] || ['#eceee6', '#4d5c4f'];
}
