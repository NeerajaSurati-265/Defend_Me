import { Link } from "react-router";

export function Home() {
  return (
    <div className="stack reading">
      <title>Defend It</title>
      <h1>You built it. Can you defend it?</h1>
      <p className="soft">
        Paste a public repo. The app reads the code, so its questions can point to real files and lines.
      </p>
      <p>
        <Link to="/new" className="button">
          Choose a project
        </Link>
      </p>
    </div>
  );
}
