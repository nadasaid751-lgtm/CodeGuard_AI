from agents.bug_agent import analyze_bugs
import json


def main():
    print("=" * 50)
    print("       CODEGUARD AI - BUG DETECTIVE")
    print("=" * 50)
    print("Enter Python code below.")
    print("Type END on a separate line to analyze.")
    print("Type EXIT to quit.")

    while True:
        print("\nEnter your code:")

        lines = []

        while True:
            line = input()

            if line.strip().upper() == "EXIT" and not lines:
                print("Goodbye!")
                return

            if line.strip().upper() == "END":
                break

            lines.append(line)

        code = "\n".join(lines)

        results = analyze_bugs(code)

        print("\nAnalysis Results:")
        print("-" * 50)

        if not results:
            print("No issues found!")
        else:
            print(json.dumps(results, indent=4, ensure_ascii=False))


if __name__ == "__main__":
    main()