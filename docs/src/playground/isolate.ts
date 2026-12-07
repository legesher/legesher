// Comments and strings as bidirectional isolates.
//
// In a right-to-left editor, a comment or string written in a left-to-right
// script (the onboarding examples' English comments, for instance) is laid
// out by the line's base direction: its leading `#` and its trailing full
// stop trade ends, so "# Say hello." reads ".Say hello #". Isolating each
// comment and string with `dir=auto` lets it take its direction from its own
// first strong character, while the line around it stays right-to-left.
//
// The ranges are exposed through EditorView.bidiIsolatedRanges as well as
// drawn, so CodeMirror's own cursor motion agrees with what is painted.

import { syntaxTree } from "@codemirror/language";
import { RangeSetBuilder } from "@codemirror/state";
import {
  Decoration,
  type DecorationSet,
  EditorView,
  ViewPlugin,
  type ViewUpdate,
} from "@codemirror/view";

import { STRING_COMMENT_NODES } from "./scan";

const isolateMark = Decoration.mark({
  class: "pg-isolate",
  attributes: { dir: "auto" },
  bidiIsolate: null,
});

function build(view: EditorView): DecorationSet {
  const builder = new RangeSetBuilder<Decoration>();
  const tree = syntaxTree(view.state);
  for (const { from, to } of view.visibleRanges) {
    tree.iterate({
      from,
      to,
      enter: (node) => {
        if (!STRING_COMMENT_NODES.has(node.name)) return;
        // A string can span lines; a mark ends at each line break anyway, so
        // each line's part is its own isolate.
        let start = node.from;
        while (start < node.to) {
          const line = view.state.doc.lineAt(start);
          const end = Math.min(node.to, line.to);
          if (end > start) builder.add(start, end, isolateMark);
          start = line.to + 1;
        }
        return false;
      },
    });
  }
  return builder.finish();
}

const isolates = ViewPlugin.fromClass(
  class {
    decorations: DecorationSet;
    constructor(view: EditorView) {
      this.decorations = build(view);
    }
    update(update: ViewUpdate) {
      if (
        update.docChanged ||
        update.viewportChanged ||
        syntaxTree(update.startState) !== syntaxTree(update.state)
      ) {
        this.decorations = build(update.view);
      }
    }
  },
  {
    decorations: (plugin) => plugin.decorations,
    provide: (plugin) =>
      EditorView.bidiIsolatedRanges.of(
        (view) => view.plugin(plugin)?.decorations ?? Decoration.none,
      ),
  },
);

const isolateTheme = EditorView.baseTheme({
  ".pg-isolate": { unicodeBidi: "isolate" },
});

/** Isolate every comment and string so each keeps its own direction. */
export function isolateCommentsAndStrings() {
  return [isolates, isolateTheme];
}
