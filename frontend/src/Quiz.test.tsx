// @vitest-environment jsdom
import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test } from "vitest";
import Quiz, { firstTrack } from "./Quiz";
import { quizzes } from "./knowledge-data";

afterEach(cleanup);

test("has at least four tracks, each with seven well-formed questions", () => {
  const tracks = Object.keys(quizzes);
  expect(tracks.length).toBeGreaterThanOrEqual(4);
  for (const track of tracks) {
    expect(quizzes[track]).toHaveLength(7);
    for (const question of quizzes[track]) {
      expect(question.options.length).toBeGreaterThanOrEqual(2);
      expect(question.correct).toBeGreaterThanOrEqual(0);
      expect(question.correct).toBeLessThan(question.options.length);
      expect(question.explanation.length).toBeGreaterThan(20);
    }
  }
});

test("requires every answer, grades the selected track, and resets on track change", async () => {
  const user = userEvent.setup();
  render(<Quiz />);
  const grade = screen.getByRole("button", { name: "Check all 7 answers" });
  expect(grade.hasAttribute("disabled")).toBe(true);
  for (const question of quizzes[firstTrack]) {
    const article = screen.getByRole("heading", { name: question.prompt }).closest("article");
    if (!article) throw new Error("Question container is missing");
    await user.click(within(article).getByRole("button", {
      name: `${String.fromCharCode(65 + question.correct)} ${question.options[question.correct]}`,
    }));
  }
  await user.click(grade);
  expect(screen.getByRole("status").textContent).toContain("7 / 7 correct");
  await user.click(screen.getByRole("button", { name: "Load Testing and Percentiles" }));
  expect(screen.queryByRole("status")).toBeNull();
  expect(screen.getByRole("button", { name: "Check all 7 answers" }).hasAttribute("disabled")).toBe(true);
});

test("does not grant credit for an incorrect answer", async () => {
  const user = userEvent.setup();
  render(<Quiz />);
  for (const question of quizzes[firstTrack]) {
    const wrong = (question.correct + 1) % question.options.length;
    const article = screen.getByRole("heading", { name: question.prompt }).closest("article");
    if (!article) throw new Error("Question container is missing");
    await user.click(within(article).getByRole("button", {
      name: `${String.fromCharCode(65 + wrong)} ${question.options[wrong]}`,
    }));
  }
  await user.click(screen.getByRole("button", { name: "Check all 7 answers" }));
  expect(screen.getByRole("status").textContent).toContain("0 / 7 correct");
});
