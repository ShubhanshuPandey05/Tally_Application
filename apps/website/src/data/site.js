/* Facts about the business, kept in one place so no component invents one. */

export const CONTACT_EMAIL = 'gaurav2tally@gmail.com';

/** The only place the app is installed or updated from. */
export const PLAY_URL =
  'https://play.google.com/store/apps/details?id=com.jsrprimesolution.bizector';

/**
 * The three hostnames the product answers on. They are separate names on one
 * backend: this site and the downloads, the API that connectors and phones
 * dial, and the management portal.
 *
 * API_HOST is the one that cannot change cheaply -- it is compiled into the
 * connector installer and the mobile app, so moving it means re-issuing both
 * to everyone who already installed them.
 */
export const SERVICE_HOST = 'bizector.jsrprimesolution.com';
export const API_HOST = 'api-bizector.jsrprimesolution.com';
export const PORTAL_HOST = 'pd-bizector.jsrprimesolution.com';

/**
 * Reports the app actually ships, grouped and named the way the app names them
 * (`report_catalog.dart`, `top_report.dart`), so a name read here is the name
 * somebody then looks for on their phone.
 */
export const REPORTS = [
  {
    group: 'Outstanding',
    items: [
      ['Receivables', 'Who owes you, and for how long'],
      ['Payables', 'What you owe your suppliers'],
      ['Sundry Debtors', 'Every party in the group, net of advances'],
      ['Sundry Creditors', 'Every party in the group, net of advances'],
      ['Ledgers', 'Closing balances across all accounts'],
    ],
  },
  {
    group: 'Transactions',
    items: [
      ['Day book', 'Every voucher, day by day'],
      ['Sales register', 'By month, customer and item'],
      ['Purchase register', 'By month, supplier and item'],
    ],
  },
  {
    group: 'Stock',
    items: [
      ['Stock summary', 'What you hold and what it is worth'],
      ['Godown summary', 'Where it is kept, godown by godown'],
      ['Running low', 'At or below reorder level'],
      ['Negative stock', 'Sold more than the books say came in'],
      ['Slow movers', 'On hand and not selling'],
    ],
  },
];

/** Shown under the heading "Top", which is why none of them repeats the word. */
export const TOP_REPORTS = [
  'Prime Customers',
  'Prime Suppliers',
  'Inactive Customers',
  'Outstanding Customers',
  'Outstanding Suppliers',
  'Customers Payment Performance',
  'Selling Products',
  'Buying Products',
  'Fast Moving Products',
  'Non-Moving Products',
  'Negative Stock Products',
  'Profitable Products',
  'Non-Profitable Products',
  'Profitable Customers',
  'Non-Profitable Customers',
  'Expense Accounts',
  'Sales Return Customers',
  'Purchase Return Suppliers',
  'Lower/Higher Rate Item Suppliers',
  'Sales Order Outstanding Customers',
  'Purchase Order Outstanding Suppliers',
  'Sales Order Item Outstanding',
  'Purchase Order Item Outstanding',
];

export const REPORT_COUNT =
  REPORTS.reduce((n, g) => n + g.items.length, 0) + TOP_REPORTS.length;
