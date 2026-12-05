import 'dart:convert';
import 'dart:typed_data';

import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/core/files/file_saver.dart';
import 'package:spendscope_app/core/formatting/dates.dart';
import 'package:spendscope_app/features/account/data/account_api.dart';

import '../../helpers/fake_backend.dart';
import '../../helpers/fixtures.dart';
import '../../helpers/pump_app.dart';

class FakeFileSaver implements FileSaver {
  final List<({String fileName, String text, String mimeType})> saved = [];
  bool cancel = false;
  List<int> lastBytes = const [];

  @override
  Future<bool> save({
    required String fileName,
    required Uint8List bytes,
    required String mimeType,
  }) async {
    if (cancel) {
      return false;
    }
    lastBytes = bytes;
    saved.add((
      fileName: fileName,
      text: utf8.decode(bytes),
      mimeType: mimeType,
    ));
    return true;
  }
}

Future<({FakeBackend backend, FakeFileSaver saver, InMemoryTokenStore store})>
openMore(WidgetTester tester, {Size size = phoneSize}) async {
  final session = savedSession();
  final saver = FakeFileSaver();
  session.backend
    ..on(
      'POST',
      'users/me/export',
      (_) => const FakeResponse(200, '{"format":"spendscope-export"}', {
        'content-type': 'application/json',
        'content-disposition':
            'attachment; filename="spendscope-export-2026-12-05.json"',
      }),
    )
    ..on(
      'GET',
      'transactions/export.csv',
      (_) => const FakeResponse(200, '﻿date,type,amount\r\n', {
        'content-type': 'text/csv; charset=utf-8',
        'content-disposition':
            'attachment; filename="spendscope-transactions.csv"',
      }),
    );
  await pumpSpendScopeApp(
    tester,
    backend: session.backend,
    tokenStore: session.store,
    size: size,
    overrides: [fileSaverProvider.overrideWithValue(saver)],
  );
  await openSection(tester, 'More');
  return (
    backend: session.backend,
    saver: saver,
    store: session.store as InMemoryTokenStore,
  );
}

void main() {
  test('the file name comes from the download, never a path', () {
    expect(
      AccountApi.fileNameFrom('attachment; filename="spendscope-x.csv"'),
      'spendscope-x.csv',
    );
    expect(AccountApi.fileNameFrom('attachment; filename="../x.csv"'), isNull);
    expect(AccountApi.fileNameFrom(null), isNull);
  });

  testWidgets('downloads all personal data to a file the user chooses', (
    tester,
  ) async {
    final app = await openMore(tester);

    await tapAndSettle(tester, find.text('Download all my data'));

    expect(app.saver.saved.single, (
      fileName: 'spendscope-export-2026-12-05.json',
      text: '{"format":"spendscope-export"}',
      mimeType: 'application/json',
    ));
    expect(
      find.text('Saved spendscope-export-2026-12-05.json'),
      findsOneWidget,
    );
  });

  testWidgets('cancelling the save dialog saves nothing and says nothing', (
    tester,
  ) async {
    final app = await openMore(tester);
    app.saver.cancel = true;

    await tapAndSettle(tester, find.text('Download all my data'));

    expect(find.byType(SnackBar), findsNothing);
  });

  testWidgets('exports this month as CSV by default', (tester) async {
    final app = await openMore(tester);

    await tapAndSettle(tester, find.text('Export transactions (CSV)'));
    await tapAndSettle(tester, find.text('Export'));

    final today = Dates.today();
    expect(
      app.backend
          .requestsTo('GET', 'transactions/export.csv')
          .single
          .queryParameters,
      {
        'from': Dates.toApi(DateTime(today.year, today.month)),
        'to': Dates.toApi(today),
      },
    );
    expect(app.saver.saved.single.mimeType, 'text/csv');
    expect(app.saver.saved.single.text, 'date,type,amount\r\n');
    // Saved byte for byte: the byte order mark Excel needs is kept.
    expect(app.saver.lastBytes.take(3), [0xEF, 0xBB, 0xBF]);
  });

  group('delete account', () {
    Future<FakeBackend> openDelete(WidgetTester tester) async {
      final app = await openMore(tester);
      await tapAndSettle(tester, find.text('Delete account'));
      return app.backend;
    }

    Finder deleteButton() =>
        find.widgetWithText(FilledButton, 'Delete my account');

    testWidgets('needs the box ticked and the password', (tester) async {
      final backend = await openDelete(tester);
      backend.on(
        'DELETE',
        'users/me',
        (_) => FakeResponse.problem(
          422,
          'wrong_password',
          errors: [
            {'field': 'password', 'message': 'The password is incorrect.'},
          ],
        ),
      );

      expect(tester.widget<FilledButton>(deleteButton()).onPressed, isNull);
      await tapAndSettle(tester, find.byType(Checkbox));
      await enterField(tester, 'Password', 'not it');
      await tapAndSettle(tester, deleteButton());

      expect(backend.lastBody('DELETE', 'users/me'), {'password': 'not it'});
      expect(find.text('The password is incorrect.'), findsOneWidget);
    });

    testWidgets('signs out and says how to cancel', (tester) async {
      final app = await openMore(tester);
      await tapAndSettle(tester, find.text('Delete account'));
      app.backend.reply('DELETE', 'users/me', 202, {
        'purge_after': '2027-01-04T10:00:00Z',
        'detail': 'Signed out everywhere.',
      });

      await tapAndSettle(tester, find.byType(Checkbox));
      await enterField(tester, 'Password', 'my password');
      await tapAndSettle(tester, deleteButton());

      expect(app.store.refreshToken, isNull, reason: 'forgotten here too');
      expect(find.text('Take control of your money.'), findsOneWidget);
      expect(
        find.textContaining('Sign in before then to cancel.'),
        findsOneWidget,
      );
    });

    for (final brightness in Brightness.values) {
      testWidgets('accessible in the ${brightness.name} theme', (tester) async {
        final semantics = tester.ensureSemantics();
        final session = savedSession();
        await pumpSpendScopeApp(
          tester,
          backend: session.backend,
          tokenStore: session.store,
          platformBrightness: brightness,
        );
        await openSection(tester, 'More');
        await tapAndSettle(tester, find.text('Delete account'));

        await expectAccessible(tester);
        semantics.dispose();
      });
    }
  });
}
