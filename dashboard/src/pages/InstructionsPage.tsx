import { useEffect, useState } from "react";
import { type Instructions, errorMessage, getInstructions } from "../api";
import { Pill } from "../components/Pills";

export function InstructionsPage() {
  const [sets, setSets] = useState<Instructions[]>();
  const [error, setError] = useState<string>();

  useEffect(() => {
    getInstructions()
      .then(setSets)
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
          What the UnderCover Agent is told when it runs the queue, and on every
          claim.
        </p>
      </section>
      {error && <p className="error">{error}</p>}
      {sets?.map((set) => (
        <section key={set.name} className="card">
          <h2>{set.title}</h2>
          <pre className="instructions">{set.text}</pre>
        </section>
      ))}
    </>
  );
}
