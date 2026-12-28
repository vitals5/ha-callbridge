import { css } from "lit";
export const styles = css`
  :host {
    display: block;
    color: var(--primary-text-color, #202f37);
    background: var(--primary-background-color, #f3f6f7);
    height: 100%;
    overflow: auto;
    --accent: #08786e;
    --line: var(--divider-color, #dce5e6);
    font: 15px/1.5 var(--paper-font-body1_-_font-family, system-ui);
  }
  * {
    box-sizing: border-box;
  }
  main {
    max-width: 1060px;
    margin: auto;
    padding: 28px 24px 80px;
  }
  header,
  nav,
  .row,
  .between {
    display: flex;
    align-items: center;
    gap: 12px;
    flex-wrap: wrap;
  }
  header {
    margin-bottom: 20px;
  }
  .between {
    justify-content: space-between;
  }
  h1,
  h2,
  h3,
  p {
    margin: 0;
  }
  h1 {
    font-size: 24px;
    letter-spacing: -0.7px;
  }
  h2 {
    font-size: 21px;
    letter-spacing: -0.4px;
  }
  h3 {
    font-size: 16px;
  }
  small,
  p,
  label,
  th {
    color: var(--secondary-text-color, #536770);
  }
  nav {
    overflow: auto;
    flex-wrap: nowrap;
    gap: 4px;
    border-bottom: 1px solid var(--line);
    margin-bottom: 24px;
  }
  button,
  input,
  select,
  a {
    font: inherit;
    border: 1px solid var(--line);
    border-radius: 11px;
    color: inherit;
    background: var(--card-background-color, #fff);
    padding: 11px 15px;
    min-height: 44px;
  }
  button,
  a {
    cursor: pointer;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 8px;
    font-weight: 600;
    white-space: nowrap;
    text-decoration: none;
  }
  button:disabled {
    opacity: 0.5;
    cursor: default;
  }
  button:hover:enabled {
    filter: brightness(0.93);
  }
  button.on,
  a {
    background: var(--accent);
    border-color: transparent;
    color: white;
  }
  nav button,
  header button {
    background: none;
    border: none;
  }
  nav button {
    border-radius: 0;
    border-bottom: 3px solid transparent;
    color: var(--secondary-text-color, #536770);
  }
  nav button[aria-current="true"] {
    border-color: #13b49f;
    color: inherit;
  }
  .danger {
    color: #c6434d;
  }
  button.stop {
    background: #bd3845;
    color: white;
    border: 0;
  }
  article,
  section {
    display: grid;
    align-content: start;
    gap: 18px;
    min-width: 0;
  }
  article {
    padding: 24px;
    border: 1px solid var(--line);
    border-radius: 20px;
    background: var(--card-background-color, #fff);
  }
  .two {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .split {
    grid-template-columns: minmax(0, 1.3fr) minmax(0, 1fr);
  }
  .hero {
    background: #103d40;
    color: #fff;
    min-height: 280px;
    align-content: center;
    justify-items: center;
    text-align: center;
    border: none;
    padding: 34px 22px;
    gap: 14px;
  }
  .hero ha-icon {
    --mdc-icon-size: 38px;
    display: grid;
    place-items: center;
    width: 78px;
    height: 78px;
    border: 1px solid #5ec1b4;
    border-radius: 50%;
    background: #23585a;
    color: #83ebd3;
  }
  .hero p {
    color: #b4d7d4;
  }
  .hero img,
  img {
    max-width: 100%;
    max-height: 270px;
    border-radius: 14px;
  }
  label {
    display: grid;
    gap: 6px;
    min-width: 0;
    font-size: 14px;
  }
  input,
  select {
    width: 100%;
    color: var(--primary-text-color, #202f37);
  }
  input[type="checkbox"] {
    width: 20px;
    min-height: 20px;
  }
  input,
  meter {
    accent-color: var(--accent);
  }
  meter {
    width: 100%;
    height: 14px;
  }
  .metrics {
    display: flex;
    justify-content: space-between;
    gap: 10px;
    flex-wrap: wrap;
  }
  .metrics span {
    display: grid;
  }
  .dot {
    width: 10px;
    height: 10px;
    background: #a9b5b8;
    border-radius: 50%;
  }
  .dot.ok {
    background: #15b297;
  }
  .table {
    overflow: auto;
  }
  table {
    border-collapse: collapse;
    white-space: nowrap;
    width: 100%;
  }
  td,
  th {
    padding: 12px;
    border-bottom: 1px solid var(--line);
    text-align: left;
  }
  hr {
    border: none;
    border-top: 1px solid var(--line);
    width: 100%;
    margin: 0;
  }
  .note {
    margin: 0 0 16px;
  }
  .hold {
    touch-action: none;
    user-select: none;
  }
  code,
  small {
    overflow-wrap: anywhere;
  }
  @media (max-width: 740px) {
    main {
      padding: 16px 12px 64px;
    }
    .two,
    .split {
      grid-template-columns: 1fr;
    }
    article {
      padding: 18px;
    }
    nav button {
      font-size: 14px;
      padding: 10px;
    }
    .hero {
      min-height: 200px;
    }
  }
`;
