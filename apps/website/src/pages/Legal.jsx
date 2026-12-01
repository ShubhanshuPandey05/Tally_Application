import '../components/docs.css';

/*
 * The privacy policy and the account-deletion page. Google Play lists both
 * addresses, so neither may move.
 *
 * The words come from the app (`legal_documents.dart`) through data/legal.json,
 * which a test in the app keeps identical. Edit them there.
 */
function Paragraphs({ items }) {
  const blocks = [];
  for (const item of items) {
    if (item.startsWith('• ')) {
      const last = blocks[blocks.length - 1];
      if (Array.isArray(last)) last.push(item.slice(2));
      else blocks.push([item.slice(2)]);
    } else {
      blocks.push(item);
    }
  }
  return blocks.map((block) =>
    Array.isArray(block) ? (
      <ul key={block[0]}>
        {block.map((line) => (
          <li key={line}>{line}</li>
        ))}
      </ul>
    ) : (
      <p key={block}>{block}</p>
    ),
  );
}

export default function Legal({ document: doc, mail }) {
  return (
    <main id="main">
      <div className="docs-hero">
        <div className="shell">
          <h1>{doc.title}</h1>
          <p>{doc.intro}</p>
        </div>
      </div>

      <div className="shell docs-layout">
        <p className="docs-toc">Last updated {doc.updated}</p>
        <div className="docs-body">
          {doc.sections.map((section, index) => (
            <section key={section.heading} id={`s${index + 1}`}>
              <h2>{section.heading}</h2>
              <Paragraphs items={section.paragraphs} />
              {mail && index === 0 ? (
                <p>
                  <a
                    className="btn"
                    href={`mailto:${mail}?subject=${encodeURIComponent('Delete my account')}`}
                  >
                    Email your request
                  </a>
                </p>
              ) : null}
            </section>
          ))}
        </div>
      </div>
    </main>
  );
}
