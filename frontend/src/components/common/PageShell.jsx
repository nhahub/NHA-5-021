export default function PageShell({ title, description, destination, children }) {
  return (
    <div className="page-shell" data-destination={destination?.key}>
      <header className="page-heading">
        <h1>{title}</h1>
        <p>{description}</p>
      </header>
      {children}
    </div>
  );
}
