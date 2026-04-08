import type { ReactNode } from "react";

export function Card(props: { title: string; accent: string; children: ReactNode; span?: string; className?: string }) {
  return (
    <section className={`card card-${props.accent} ${props.span ?? "span-12"} ${props.className ?? ""}`}>
      <h2>{props.title}</h2>
      {props.children}
    </section>
  );
}
