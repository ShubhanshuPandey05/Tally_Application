/// The SMS step at signup must never be what stops somebody signing up.
///
/// On 2026-12-05 every signup on the Play build stopped at "We could not send
/// a code just now": the Firebase project has phone sign-in with no SMS
/// billing, so every send fails, and the app was showing the code sheet while
/// the server was answering "off".
library;

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:bizector/src/app/theme.dart';
import 'package:bizector/src/features/auth/application/auth_features.dart';
import 'package:bizector/src/features/auth/data/phone_proof.dart';
import 'package:bizector/src/features/auth/presentation/phone_code_sheet.dart';

/// Firebase on a project without SMS billing: every send is refused.
class _NoSmsBilling implements PhoneProof {
  int sends = 0;

  @override
  Future<PhoneCodeSession> sendCode(String phone, {int? resendToken}) async {
    sends += 1;
    throw const PhoneProofException('We could not send a code just now. Please try again.');
  }
}

/// What `/v1/public/config` answers; null is a server that cannot be reached.
String? _serverSays;

class _Signup {
  _Signup(this.container, this.proof, this.outcomes);

  final ProviderContainer container;
  final _NoSmsBilling proof;

  /// What [provePhoneIfNeeded] returned or threw, once it has.
  final List<Object?> outcomes;
}

Future<_Signup> _open(WidgetTester tester) async {
  final _NoSmsBilling proof = _NoSmsBilling();
  final ProviderContainer container = ProviderContainer(
    overrides: <Override>[
      firebaseReadyProvider.overrideWithValue(true),
      phoneProofProvider.overrideWithValue(proof),
      authFeaturesProvider.overrideWith(
        (Ref ref) async => AuthFeatures(phoneVerification: _serverSays, passwordReset: false),
      ),
    ],
  );
  addTearDown(container.dispose);
  final List<Object?> outcomes = <Object?>[];
  await tester.pumpWidget(
    UncontrolledProviderScope(
      container: container,
      child: MaterialApp(
        theme: AppTheme.light(),
        home: Scaffold(
          body: Consumer(
            builder: (BuildContext context, WidgetRef ref, _) => TextButton(
              onPressed: () async {
                try {
                  outcomes.add(await provePhoneIfNeeded(context, ref, '98765 43210'));
                } catch (error) {
                  outcomes.add(error);
                }
              },
              child: const Text('Create account'),
            ),
          ),
        ),
      ),
    ),
  );
  return _Signup(container, proof, outcomes);
}

Future<void> _submit(WidgetTester tester) async {
  await tester.tap(find.text('Create account'));
  for (int i = 0; i < 4; i++) {
    await tester.pump(const Duration(milliseconds: 300));
  }
}

void main() {
  testWidgets('asks the server afresh, not the answer cached at start', (WidgetTester tester) async {
    _serverSays = 'optional';
    final _Signup signup = await _open(tester);
    await signup.container.read(authFeaturesProvider.future);

    _serverSays = 'off';
    await _submit(tester);

    expect(find.text('Confirm your mobile number'), findsNothing);
    expect(signup.proof.sends, 0);
    expect(signup.outcomes, <Object?>[null]);
  });

  testWidgets('texts nothing when the server cannot be asked', (WidgetTester tester) async {
    _serverSays = null;
    final _Signup signup = await _open(tester);

    await _submit(tester);

    expect(find.text('Confirm your mobile number'), findsNothing);
    expect(signup.proof.sends, 0);
    expect(signup.outcomes, <Object?>[null]);
  });

  testWidgets('goes on without a code the server does not require', (WidgetTester tester) async {
    _serverSays = 'optional';
    final _Signup signup = await _open(tester);

    await _submit(tester);
    expect(find.text('We could not send a code just now. Please try again.'), findsOneWidget);

    await tester.tap(find.text('Continue without a code'));
    await tester.pumpAndSettle();

    expect(find.text('Confirm your mobile number'), findsNothing);
    expect(signup.outcomes, <Object?>[null]);
  });

  testWidgets('offers no way past a code the server requires', (WidgetTester tester) async {
    _serverSays = 'required';
    final _Signup signup = await _open(tester);

    await _submit(tester);
    await tester.pump(const Duration(seconds: 31));

    expect(find.text('We could not send a code just now. Please try again.'), findsOneWidget);
    expect(find.text('Continue without a code'), findsNothing);

    await tester.tap(find.text('Change number'));
    await tester.pumpAndSettle();
    expect(signup.outcomes.single, isA<PhoneProofCancelled>());
  });
}
