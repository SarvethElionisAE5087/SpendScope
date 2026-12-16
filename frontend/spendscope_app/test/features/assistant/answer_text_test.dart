// How an assistant answer is formatted in the chat (T-524): bold and bullets
// only, never links.
import 'package:flutter/gestures.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/features/assistant/presentation/answer_text.dart';

/// The answer's pieces of text, each with whether it is bold.
List<(String, bool)> parts(String text) {
  final found = <(String, bool)>[];
  answerSpan(text).visitChildren((span) {
    if (span is TextSpan && span.text != null) {
      found.add((span.text!, span.style?.fontWeight == FontWeight.w700));
    }
    return true;
  });
  return found;
}

String shown(String text) => answerSpan(text).toPlainText();

void main() {
  test('plain text stays as it is', () {
    expect(parts('You spent ₹2,000.00.'), [('You spent ₹2,000.00.', false)]);
  });

  test('**bold** becomes bold, without the asterisks', () {
    expect(parts('You spent **₹2,000.00** in **November 2026**.'), [
      ('You spent ', false),
      ('₹2,000.00', true),
      (' in ', false),
      ('November 2026', true),
      ('.', false),
    ]);
  });

  test('an unclosed or line-crossing ** stays as typed', () {
    expect(shown('Rent ** maybe'), 'Rent ** maybe');
    expect(shown('**Food\nTravel**'), '**Food\nTravel**');
  });

  test('lines starting with "- " or "* " become bullets', () {
    expect(
      shown('By category:\n- Food: **₹1,500.00**\n  * Travel: ₹500.00'),
      'By category:\n• Food: ₹1,500.00\n• Travel: ₹500.00',
    );
    // Bold at the start of a line, or a negative amount, is not a bullet.
    expect(
      shown('**Total**: ₹2,000.00\n-₹800.00'),
      'Total: ₹2,000.00\n-₹800.00',
    );
  });

  test('links stay plain text and nothing can be tapped', () {
    const text = 'See [your bank](https://bank.test) or https://example.test';
    final span = answerSpan(text);

    expect(span.toPlainText(), text);
    span.visitChildren((child) {
      expect((child as TextSpan).recognizer, isNull);
      expect(child.recognizer is TapGestureRecognizer, isFalse);
      return true;
    });
  });

  test('the style given applies to the whole answer', () {
    const style = TextStyle(color: Color(0xFF123456));

    expect(answerSpan('Hi', style: style).style, style);
  });
}
