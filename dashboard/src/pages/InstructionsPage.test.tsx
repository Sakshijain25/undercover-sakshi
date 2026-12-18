import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { mockApi } from "../testing";
import { InstructionsPage } from "./InstructionsPage";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("shows both sets of the agent's instructions, read only", async () => {
  mockApi({
    "GET /api/agent/instructions": () => [
      {
        name: "queue",
        title: "Running the queue",
        text: "# Running the queue",
      },
      { name: "claim", title: "Working a claim", text: "# Working a claim" },
    ],
  });
  render(<InstructionsPage />);
  expect(
    await screen.findByRole("heading", { name: "Running the queue" }),
  ).toBeDefined();
  expect(
    screen.getByRole("heading", { name: "Working a claim" }),
  ).toBeDefined();
  expect(screen.getByText("# Working a claim")).toBeDefined();
  expect(screen.getByText("Read only")).toBeDefined();
  expect(screen.queryByRole("textbox")).toBeNull();
  expect(screen.queryByRole("button")).toBeNull();
});

it("says when the backend isn't answering", async () => {
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("offline")));
  render(<InstructionsPage />);
  expect(await screen.findByText("The backend isn't answering")).toBeDefined();
});
