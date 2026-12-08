import { useEffect, useState } from "react";
import { errorMessage, getInstructions } from "../api";
import { Pill } from "../components/Pills";

export function InstructionsPage() {
  const [text, setText] = useState<string>();
  const [error, setError] = useState<string>();

  useEffect(() => {
    getInstructions()
      .then((instructions) => {
        setText(instructions.text);
      })
      .catch((e: unknown) => {
        setError(errorMessage(e));
      });
  }, []);

  return (
    <>
      <section className="hero">
        <h1>
          The agent's instructions <Pill tone="lavender">Read only</Pill>
        </h1>
        <p className="tagline">
          What the UnderCover Agent is told on every claim.
        </p>
      </section>
      {error && <p className="error">{error}</p>}
      {text && (
        <div className="card">
          <pre className="instructions">{text}</pre>
        </div>
      )}
    </>
  );
}
