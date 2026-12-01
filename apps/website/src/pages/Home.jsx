import Stage from '../components/Stage.jsx';
import Entry from '../components/Entry.jsx';
import People from '../components/People.jsx';
import Reports from '../components/Reports.jsx';
import Connect from '../components/Connect.jsx';
import Security from '../components/Security.jsx';
import Downloads from '../components/Downloads.jsx';
import Faq from '../components/Faq.jsx';

export default function Home() {
  return (
    <main id="main">
      <Stage />
      <Entry />
      <People />
      <Reports />
      <Connect />
      <Security />
      <Downloads />
      <Faq />
    </main>
  );
}
