/// The Terms of Use and Privacy Policy screens.
///
/// Both are linked from sign-up, so the thing worth pinning is that they open
/// from the auth screens and render every section without an account behind
/// them.
library;

import 'dart:convert';
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:bizector/src/app/router.dart';
import 'package:bizector/src/app/theme.dart';
import 'package:bizector/src/features/legal/domain/legal_documents.dart';
import 'package:bizector/src/features/legal/presentation/delete_account_screen.dart';
import 'package:bizector/src/features/legal/presentation/legal_screen.dart';

Widget _app() {
  final GoRouter router = GoRouter(
    routes: <RouteBase>[
      GoRoute(
        path: '/',
        builder: (BuildContext context, GoRouterState state) => const Scaffold(
          body: Center(
              child:
                  LegalLinks(lead: 'By creating an account you agree to the')),
        ),
      ),
      GoRoute(
        path: Routes.terms,
        builder: (BuildContext context, GoRouterState state) =>
            const LegalScreen(document: termsOfUse),
      ),
      GoRoute(
        path: Routes.privacy,
        builder: (BuildContext context, GoRouterState state) =>
            const LegalScreen(document: privacyPolicy),
      ),
    ],
  );
  return MaterialApp.router(theme: AppTheme.light(), routerConfig: router);
}

Map<String, Object?> _json(LegalDocument document) => <String, Object?>{
      'title': document.title,
      'updated': document.updated,
      'intro': document.intro,
      'sections': <Object?>[
        for (final LegalSection section in document.sections)
          <String, Object?>{
            'heading': section.heading,
            'paragraphs': section.paragraphs,
          },
      ],
    };

void main() {
  test('the website publishes exactly the text the app shows', () {
    // Google Play compares the two, and so can a customer: a policy that says
    // one thing at sign-up and another on the site is neither.
    final File file = File('../website/src/data/legal.json');
    final String wanted =
        '${const JsonEncoder.withIndent('  ').convert(<String, Object?>{
          'contact': LegalDetails.contactEmail,
          'privacy': _json(privacyPolicy),
          'deletion': _json(accountDeletion),
        })}\n';
    if (Platform.environment['UPDATE_LEGAL'] == '1') {
      file.writeAsStringSync(wanted);
    }
    expect(file.readAsStringSync().replaceAll('\r\n', '\n'), wanted,
        reason: 'run this test with UPDATE_LEGAL=1 to rewrite the file');
  });

  test('no blank is left for the owner to fill in', () {
    for (final LegalDocument document in <LegalDocument>[
      termsOfUse,
      privacyPolicy,
      accountDeletion,
    ]) {
      expect(jsonEncode(_json(document)['sections']), isNot(contains(RegExp(r'\[[A-Za-z]'))));
      expect(document.intro, isNot(contains('[')));
    }
  });

  test('the deletion email is addressed to us and reads cleanly', () {
    final Uri mail = deletionRequestEmail(business: 'A & B Traders', email: 'a@b.in');
    expect(mail.scheme, 'mailto');
    expect(mail.path, LegalDetails.contactEmail);
    expect(mail.query, isNot(contains('+')),
        reason: 'mail apps show a plus sign where a space was meant');
    expect(Uri.decodeComponent(mail.query), contains('Business name: A & B Traders'));
  });

  for (final LegalDocument document in <LegalDocument>[
    termsOfUse,
    privacyPolicy,
    accountDeletion,
  ]) {
    testWidgets('${document.title} renders every section',
        (WidgetTester tester) async {
      await tester.pumpWidget(MaterialApp(
        theme: AppTheme.light(),
        home: LegalScreen(document: document),
      ));

      expect(find.text(document.title), findsOneWidget);
      expect(find.text('Last updated ${document.updated}'), findsOneWidget);
      for (final LegalSection section in document.sections) {
        await tester.scrollUntilVisible(find.text(section.heading), 120);
        expect(find.text(section.heading), findsOneWidget);
      }
    });
  }

  testWidgets('the links open each document and Back returns',
      (WidgetTester tester) async {
    await tester.pumpWidget(_app());

    await tester.tap(find.text('Terms of Use'));
    await tester.pumpAndSettle();
    expect(find.text(termsOfUse.intro), findsOneWidget);

    await tester.pageBack();
    await tester.pumpAndSettle();
    await tester.tap(find.text('Privacy Policy'));
    await tester.pumpAndSettle();
    expect(find.text(privacyPolicy.intro), findsOneWidget);

    await tester.pageBack();
    await tester.pumpAndSettle();
    expect(find.textContaining('By creating an account'), findsOneWidget);
  });
}
