
function PlaceholderPage({ title, description }) {
  return (
    <div className="placeholder-page">
      <h1>{title}</h1>
      <p>{description}</p>

      <div className="placeholder-card">
        <p>This page will be implemented in the next development batches.</p>
      </div>
    </div>
  );
}

export default PlaceholderPage;
