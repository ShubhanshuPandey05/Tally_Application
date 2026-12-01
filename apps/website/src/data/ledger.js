/*
 * The sample company's books, as the app's own screenshots show them.
 *
 * Not typed by hand and not made up for the page. These rows come out of the
 * demo generator (`apps/backend/.../demo_books.py`) for 17 November 2026, the
 * day the screenshots in /shots were taken, so the three sales below add up to
 * the figure on the phone beside them to the paisa. If the screenshots are
 * retaken, regenerate this file with them: a page about trusting a figure
 * cannot afford one that does not add up.
 */

export const COMPANY = 'Shree Balaji Electricals & Hardware';

/* [date, particulars, voucher type, voucher number, amount], sixteen to a page */
export const DAYBOOK = [
  [
    ["10-Nov-26", "Verma Hardware Stores", "Sales", "S/2627/0745", 7257.0],
    ["10-Nov-26", "Krishna Electricals", "Sales", "S/2627/0746", 14081.29],
    ["10-Nov-26", "Sai Traders", "Sales", "S/2627/0747", 3419.64],
    ["10-Nov-26", "Polycab Wires Pvt Ltd", "Purchase", "P/2627/0097", 97491.6],
    ["10-Nov-26", "Raj Enterprises", "Receipt", "R/2627/0290", 12191.76],
    ["11-Nov-26", "Krishna Electricals", "Sales", "S/2627/0748", 13918.1],
    ["11-Nov-26", "New Light House", "Sales", "S/2627/0749", 3658.0],
    ["11-Nov-26", "Krishna Electricals", "Sales", "S/2627/0750", 9392.32],
    ["11-Nov-26", "Verma Hardware Stores", "Receipt", "R/2627/0291", 27539.12],
    ["11-Nov-26", "Maheshwari Electricals", "Receipt", "R/2627/0292", 28526.78],
    ["12-Nov-26", "New Light House", "Sales", "S/2627/0751", 2346.43],
    ["12-Nov-26", "Verma Hardware Stores", "Sales", "S/2627/0752", 14304.33],
    ["12-Nov-26", "Maheshwari Electricals", "Sales", "S/2627/0753", 26493.36],
    ["12-Nov-26", "Maheshwari Electricals", "Sales", "S/2627/0754", 7257.65],
    ["12-Nov-26", "Maheshwari Electricals", "Receipt", "R/2627/0293", 16117.71],
    ["12-Nov-26", "Havells India Ltd", "Payment", "PY/2627/0183", 34385.2],
  ],
  [
    ["12-Nov-26", "Electricity Charges", "Payment", "PY/2627/0184", 11400.0],
    ["12-Nov-26", "Telephone & Internet", "Payment", "PY/2627/0185", 3200.0],
    ["13-Nov-26", "Agarwal Sanitary & Electricals", "Sales", "S/2627/0755", 20071.8],
    ["13-Nov-26", "New Light House", "Sales", "S/2627/0756", 1031.32],
    ["13-Nov-26", "Bhatia Trading Co.", "Sales", "S/2627/0757", 7629.17],
    ["13-Nov-26", "Maheshwari Electricals", "Sales", "S/2627/0758", 3994.65],
    ["13-Nov-26", "Schneider Electric India", "Purchase", "P/2627/0098", 26255.0],
    ["13-Nov-26", "Bhatia Trading Co.", "Receipt", "R/2627/0294", 23558.99],
    ["13-Nov-26", "Agarwal Sanitary & Electricals", "Receipt", "R/2627/0295", 17396.21],
    ["13-Nov-26", "Havells India Ltd", "Payment", "PY/2627/0186", 20443.5],
    ["14-Nov-26", "New Light House", "Sales", "S/2627/0759", 7911.31],
    ["14-Nov-26", "Maheshwari Electricals", "Sales", "S/2627/0760", 9556.88],
    ["14-Nov-26", "Deepak Electric Works", "Sales", "S/2627/0761", 1064.95],
    ["14-Nov-26", "Om Sai Constructions", "Sales", "S/2627/0762", 4532.77],
    ["14-Nov-26", "Maheshwari Electricals", "Sales", "S/2627/0763", 9767.14],
    ["14-Nov-26", "Havells India Ltd", "Purchase", "P/2627/0099", 22679.6],
  ],
  [
    ["14-Nov-26", "Krishna Electricals", "Receipt", "R/2627/0296", 29605.21],
    ["14-Nov-26", "Schneider Electric India", "Payment", "PY/2627/0187", 37807.2],
    ["16-Nov-26", "New Light House", "Sales", "S/2627/0764", 251.81],
    ["16-Nov-26", "Raj Enterprises", "Sales", "S/2627/0765", 15151.32],
    ["16-Nov-26", "Maheshwari Electricals", "Sales", "S/2627/0766", 1354.64],
    ["16-Nov-26", "Metro Interiors", "Sales", "S/2627/0767", 3033.19],
    ["16-Nov-26", "Krishna Electricals", "Receipt", "R/2627/0297", 22659.41],
    ["16-Nov-26", "Bhatia Trading Co.", "Receipt", "R/2627/0298", 16391.92],
    ["16-Nov-26", "Bajaj Electricals Ltd", "Payment", "PY/2627/0188", 118059.0],
    ["16-Nov-26", "Usha International", "Payment", "PY/2627/0189", 85963.0],
    ["17-Nov-26", "Raj Enterprises", "Sales", "S/2627/0768", 3548.26],
    ["17-Nov-26", "Krishna Electricals", "Sales", "S/2627/0769", 251.81],
    ["17-Nov-26", "New Light House", "Sales", "S/2627/0770", 16070.18],
    ["17-Nov-26", "Sai Traders", "Receipt", "R/2627/0299", 24428.36],
    ["17-Nov-26", "Agarwal Sanitary & Electricals", "Receipt", "R/2627/0300", 4884.2],
    ["17-Nov-26", "Agarwal Sanitary & Electricals", "Receipt", "R/2627/0301", 4884.19],
  ]
];

/* [party, bills, pending, overdue] */
export const DEBTORS = [
    ["Maheshwari Electricals", 54, 509014.32, 315293.25],
    ["Verma Hardware Stores", 48, 390806.87, 255949.22],
    ["Raj Enterprises", 39, 387277.27, 156283.59],
    ["Krishna Electricals", 43, 375359.97, 211816.63],
    ["Sai Traders", 42, 362634.77, 308021.69],
    ["New Light House", 38, 268436.04, 231867.73],
    ["Bhatia Trading Co.", 23, 220424.97, 125025.99],
    ["Agarwal Sanitary & Electricals", 23, 175800.17, 135361.45],
    ["Deepak Electric Works", 19, 157738.67, 132751.46],
    ["Om Sai Constructions", 16, 150907.03, 68135.22],
    ["Shanti Builders", 14, 119268.88, 42535.13],
    ["Metro Interiors", 10, 54902.06, 34310.76],
  ];

/* [item, quantity, unit, rate, value] */
export const STOCK = [
    ["Polycab Wire 1.5mm 90m", 71.0, "Roll", 1620.0, 115020.0],
    ["Bajaj Ceiling Fan 1200mm", 62.0, "Nos", 1450.0, 89900.0],
    ["Finolex Wire 1.0mm 90m", 75.0, "Roll", 1150.0, 86250.0],
    ["Usha Water Heater 15L", 19.0, "Nos", 4200.0, 79800.0],
    ["V-Guard Stabilizer 4kVA", 21.0, "Nos", 2350.0, 49350.0],
    ["Legrand Modular Plate 4M", 218.0, "Nos", 210.0, 45780.0],
    ["Orient Exhaust Fan 150mm", 55.0, "Nos", 780.0, 42900.0],
    ["Crompton Table Fan 400mm", 36.0, "Nos", 1180.0, 42480.0],
    ["PVC Conduit Pipe 25mm", 500.0, "Nos", 78.0, 39000.0],
    ["Philips Tube Light 20W", 262.0, "Nos", 140.0, 36680.0],
    ["Havells LED Bulb 9W", 500.0, "Nos", 62.0, 31000.0],
    ["Anchor Switch 6A", 980.0, "Nos", 28.0, 27440.0],
    ["Schneider DB 8 Way", 30.0, "Nos", 890.0, 26700.0],
    ["Syska LED Panel 12W", 95.0, "Nos", 245.0, 23275.0],
    ["Havells MCB 16A SP", 119.0, "Nos", 165.0, 19635.0],
    ["Copper Lug 25mm", 980.0, "Nos", 12.0, 11760.0],
  ];

/* [party, bills, amount] -- 1 April to 17 November 2026, ten largest */
export const CUSTOMERS = [
    ["Maheshwari Electricals", 99, 894718.77],
    ["Raj Enterprises", 90, 869824.53],
    ["Verma Hardware Stores", 99, 800241.01],
    ["Krishna Electricals", 84, 754409.96],
    ["Sai Traders", 82, 694153.98],
    ["New Light House", 72, 608266.34],
    ["Bhatia Trading Co.", 54, 461287.2],
    ["Deepak Electric Works", 35, 346702.5],
    ["Om Sai Constructions", 39, 333324.51],
    ["Agarwal Sanitary & Electricals", 52, 327010.36],
  ];

const INR = new Intl.NumberFormat('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
export const money = (n) => INR.format(n);
export const total = (rows, i) => rows.reduce((sum, r) => sum + Math.round(r[i] * 100), 0) / 100;
