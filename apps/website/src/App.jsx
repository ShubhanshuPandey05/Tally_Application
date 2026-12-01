import { useEffect } from 'react';

import Nav from './components/Nav.jsx';
import Footer from './components/Footer.jsx';
import Home from './pages/Home.jsx';
import Docs from './pages/Docs.jsx';
import Legal from './pages/Legal.jsx';
import legal from './data/legal.json';
import { useRoute } from './router.jsx';

/* Every page that is not the home page: what it is called, and what it draws. */
const PAGES = {
  '/docs': ['Setup guide, Bizector', <Docs />],
  '/privacy': ['Privacy policy, Bizector', <Legal document={legal.privacy} />],
  '/delete-account': [
    'Delete your account, Bizector',
    <Legal document={legal.deletion} mail={legal.contact} />,
  ],
};

export default function App() {
  const route = useRoute();

  // A hash in the URL on first load points at a section that has not rendered
  // yet, so the browser's own anchor jump lands nowhere. One frame is enough.
  useEffect(() => {
    const id = window.location.hash.slice(1);
    if (!id) return;
    requestAnimationFrame(() => {
      document.getElementById(id)?.scrollIntoView();
    });
  }, []);

  useEffect(() => {
    document.title = PAGES[route]?.[0] ?? 'Bizector: your TallyPrime, on your phone';
  }, [route]);

  return (
    <>
      <a className="skip" href="#main">
        Skip to content
      </a>
      <Nav />
      {PAGES[route]?.[1] ?? <Home />}
      <Footer />
    </>
  );
}
