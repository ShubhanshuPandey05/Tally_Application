/// A notification that arrives with the app open.
///
/// Android draws nothing in that case, so this snack bar is the only sign the
/// message arrived at all: it has to carry the words, and offer a way to the
/// screen the notification is about when there is one.
library;

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:bizector/src/app/theme.dart';
import 'package:bizector/src/features/notifications/in_app_notice.dart';

Future<void> _show(WidgetTester tester, SnackBar notice) async {
  await tester.pumpWidget(
    MaterialApp(
      theme: AppTheme.light(),
      home: Scaffold(
        body: Builder(
          builder: (BuildContext context) => TextButton(
            onPressed: () => ScaffoldMessenger.of(context).showSnackBar(notice),
            child: const Text('go'),
          ),
        ),
      ),
    ),
  );
  await tester.tap(find.text('go'));
  await tester.pump();
  await tester.pump(const Duration(milliseconds: 750));
}

void main() {
  testWidgets('shows the title and the message', (WidgetTester tester) async {
    await _show(
      tester,
      inAppNotice(title: 'Short break tonight', body: 'Figures stay readable.'),
    );

    expect(find.text('Short break tonight'), findsOneWidget);
    expect(find.text('Figures stay readable.'), findsOneWidget);
    expect(find.text('Open'), findsNothing, reason: 'an announcement routes nowhere');
  });

  testWidgets('offers the screen it is about', (WidgetTester tester) async {
    bool opened = false;
    await _show(
      tester,
      inAppNotice(
        title: 'Your receipt reached TallyPrime',
        body: '',
        onOpen: () => opened = true,
      ),
    );

    expect(find.text('Your receipt reached TallyPrime'), findsOneWidget);
    await tester.tap(find.text('Open'));
    expect(opened, isTrue);
  });
}
