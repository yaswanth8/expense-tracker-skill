# Categories

Use exactly these names. The dashboard, budgets and summaries group by them, so a new spelling ("Food", "Restaurants") splits a category in two.

| Category | Covers | Typical merchants |
|---|---|---|
| Groceries | supermarkets, food delivery of groceries, bakeries for home | Trader Joe's, Whole Foods, Kroger, Costco (food), BigBasket, Tesco |
| Dining | restaurants, cafes, bars, takeout and meal delivery | Starbucks, Chipotle, DoorDash, Uber Eats, Swiggy, Zomato |
| Transport | rideshare, taxis, transit, fuel, parking, tolls, car service | Uber, Lyft, Shell, Chevron, BART, Metro, parking garages |
| Shopping | clothes, electronics, household goods, general retail | Amazon, Target, Walmart, Best Buy, IKEA, Flipkart |
| Bills | utilities, phone, internet, insurance | PG&E, Comcast, Verizon, AT&T, Geico, Airtel, Jio |
| Housing | rent, mortgage, HOA, repairs, furniture for the home | landlords, Home Depot, Lowe's |
| Health | pharmacy, doctor, dental, vision, gym | CVS, Walgreens, Apollo Pharmacy, clinics, Planet Fitness |
| Entertainment | movies, events, games, hobbies, books for fun | AMC, Ticketmaster, Steam, BookMyShow |
| Subscriptions | recurring digital services | Netflix, Spotify, iCloud, Claude, YouTube Premium, Adobe |
| Travel | flights, hotels, rental cars, trip bookings | Delta, United, Marriott, Airbnb, Expedia, IndiGo |
| Personal care | haircuts, salons, cosmetics, laundry | Great Clips, Sephora, Ulta |
| Education | courses, tuition, textbooks, exam fees | Coursera, Udemy, universities |
| Gifts & giving | gifts, donations, charity | GoFundMe, Red Cross |
| Fees | bank fees, late fees, interest, ATM fees, service charges | banks, card issuers |
| Other | anything that fits nowhere above | |

## Edge cases

- **Mixed receipts** (Target with groceries and a lamp): use the category of the larger share. Split only if the user asks.
- **Warehouse clubs and Amazon**: Shopping unless the receipt is mostly food (then Groceries).
- **Gas station**: fuel is Transport; a snack-only receipt from the shop is Dining.
- **Coffee beans at a supermarket** are Groceries; coffee at a cafe is Dining.
- **Refunds**: negative amount, original category, merchant as on the refund.
- **Not expenses, skip on import**: credit card payments, transfers between the user's own accounts, ATM withdrawals already logged as cash spending, salary and other income. Say how many rows you skipped and why in one line.
- **Reimbursable / work expenses**: log them normally and add `"note": "reimbursable"` so they can be filtered later. For personal deductions use the `deductible` field (`tax-goals-cards.md`); this skill isn't an accounting tool.
- **Splitting a bill with friends**: log only the user's share, with `"note": "split, total $X"`.
