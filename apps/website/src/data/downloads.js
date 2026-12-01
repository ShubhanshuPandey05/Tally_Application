/*
 * What is actually downloadable.
 *
 * The authority is /downloads/manifest.json, which `python run.py publish`
 * generates by measuring the bytes being served -- version, SHA-256 and size
 * are never typed by a human, because a hand-copied checksum is how you ship an
 * update every client refuses. `useManifest()` fetches it at runtime, so the
 * moment a new build is published this page is correct without a rebuild.
 *
 * The constants below are the fallback used until that fetch resolves, and on a
 * dev server where no manifest exists. They describe the LAST PUBLISHED build,
 * which is not necessarily the version in the source tree -- publishing is what
 * moves them.
 */

export const PUBLISHED = {
  connector: {
    version: '0.12.0',
    file: 'BizectorConnector-Setup-0.12.0.exe',
    url: '/downloads/BizectorConnector-Setup-0.12.0.exe',
    size_bytes: 49458810,
    sha256: '64a459d80adbbd567a5c4459b38552ae6be7d7a47d24f4cd57f55403ca8bc5ae',
  },
  android: {
    version: '0.15.0',
    file: 'Bizector-0.15.0.apk',
    url: '/downloads/Bizector-0.15.0.apk',
    size_bytes: 39246384,
    sha256: '24c2c3c42983fcedacca899ed2efa17b367e2f28630adb8b4da3e256ec075803',
  },
};

/** The three things a customer does, in order. */
export const SETUP_STEPS = [
  {
    n: '1',
    title: 'Let Tally answer',
    body:
      'In TallyPrime: F1, Settings, Connectivity, Client/Server configuration. Set “TallyPrime acts as” to Both, on port 9000.',
  },
  {
    n: '2',
    title: 'Install the connector and sign in',
    body:
      'On that same PC, with the email you registered in the app. Away from the PC? Scan the code its window shows, from anywhere.',
  },
  {
    n: '3',
    title: 'Choose your companies',
    body:
      'Any company open in Tally. History is read in small slices with pauses between them, so billing carries on while it fills in.',
  },
];
