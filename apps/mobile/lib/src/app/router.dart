import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../core/model/figures.dart';
import '../core/widgets/period_picker.dart';
import '../core/widgets/primitives.dart';
import '../features/auth/application/auth_controller.dart';
import '../features/auth/presentation/add_phone_screen.dart';
import '../features/auth/presentation/forgot_password_screen.dart';
import '../features/auth/presentation/sign_in_screen.dart';
import '../features/auth/presentation/sign_up_screen.dart';
import '../features/companies/presentation/company_picker_screen.dart';
import '../features/companies/presentation/link_company_screen.dart';
import '../features/connectors/presentation/connector_detail_screen.dart';
import '../features/connectors/presentation/connectors_screen.dart';
import '../features/connectors/presentation/pair_connector_screen.dart';
import '../features/dashboard/presentation/dashboard_screen.dart';
import '../features/entries/domain/entry_draft.dart';
import '../features/entries/presentation/new_entry_screen.dart';
import '../features/entries/presentation/pending_entries_screen.dart';
import '../features/legal/domain/legal_documents.dart';
import '../features/legal/presentation/delete_account_screen.dart';
import '../features/legal/presentation/legal_screen.dart';
import '../features/reports/presentation/daybook_screen.dart';
import '../features/reports/presentation/godown_screen.dart';
import '../features/reports/presentation/group_outstanding_screen.dart';
import '../features/reports/presentation/ledgers_screen.dart';
import '../features/reports/presentation/outstanding_screen.dart';
import '../features/reports/presentation/party_outstanding_screen.dart';
import '../features/reports/presentation/reports_screen.dart';
import '../features/reports/presentation/slow_moving_screen.dart';
import '../features/reports/presentation/register_screen.dart';
import '../features/reports/presentation/stock_item_screen.dart';
import '../features/reports/presentation/stock_screen.dart';
import '../features/reports/presentation/ledger_group_screen.dart';
import '../features/reports/presentation/ledger_statement_screen.dart';
import '../features/reports/presentation/voucher_screen.dart';
import '../features/reports/domain/reports.dart';
import '../features/settings/presentation/settings_screen.dart';
import '../features/summary/presentation/monthly_summary_screen.dart';
import '../features/summary/presentation/summary_screen.dart';
import '../features/team/presentation/change_password_screen.dart';
import '../features/team/presentation/team_screen.dart';
import '../features/top_reports/presentation/top_report_screen.dart';
import '../features/top_reports/presentation/top_reports_screen.dart';
import 'shell.dart';

class Routes {
  const Routes._();

  static const String splash = '/splash';
  static const String signIn = '/sign-in';
  static const String signUp = '/sign-up';
  static const String forgotPassword = '/forgot-password';

  /// Readable signed in or out: sign-up links to the first two, and somebody
  /// must be able to read what they agree to before they have an account.
  /// Deletion stays reachable for an account that has lapsed.
  static const String terms = '/legal/terms';
  static const String privacy = '/legal/privacy';
  static const String deleteAccount = '/legal/delete-account';
  static const String dashboard = '/';
  static const String reports = '/reports';
  static const String summary = '/summary';

  /// The two report sets behind the Summary tab's cards, opened over it.
  static const String monthlySummary = '/summary/monthly';
  static const String topReports = '/summary/top';

  /// One Top Prime report, named by its key: `?key=customers`.
  static const String topReport = '/summary/top/report';
  static const String settings = '/settings';
  static const String companies = '/companies';
  static const String connectors = '/connectors';
  static const String pairConnector = '/connectors/new';
  static const String daybook = '/reports/daybook';
  static const String outstanding = '/reports/outstanding';
  static const String groupOutstanding = '/reports/outstanding/group';
  static const String partyOutstanding = '/reports/outstanding/party';
  static const String stock = '/reports/stock';
  static const String ledgers = '/reports/ledgers';
  static const String slowMoving = '/reports/slow-moving';

  /// Creating something, rather than looking at it. Takes the kind as a
  /// query parameter so a shortcut can open straight onto a receipt, which
  /// is the one people reach for at a counter.
  static const String newEntry = '/entries/new';

  /// What has not reached TallyPrime yet. Reachable from the dashboard
  /// badge, which is the only thing standing between a held entry and
  /// somebody assuming it was recorded.
  static const String pendingEntries = '/entries/pending';

  // Drill-downs. Each takes what it is about as a query parameter rather than a
  // path segment: a ledger or an item is named by a customer, and those names
  // contain slashes, ampersands and full stops that a path would have to fight.
  static const String voucher = '/reports/voucher';
  static const String ledgerStatement = '/reports/ledger-statement';
  static const String ledgerGroup = '/reports/ledgers/group';
  static const String register = '/reports/register';
  static const String stockMovement = '/reports/stock/movement';
  static const String godowns = '/reports/stock/godowns';
  static const String godownItems = '/reports/stock/godowns/items';
  static const String team = '/team';
  static const String changePassword = '/change-password';
  static const String addPhone = '/add-phone';
}

/// Where a voucher row goes when it is tapped, or null when it cannot go
/// anywhere.
///
/// One function rather than the same string built at each of the four places
/// that list vouchers. A row whose [TransactionLine.key] is null -- an older
/// backend, which does not send one -- returns null here, and callers render it
/// as a plain row: an inert tap that looks live is worse than no tap at all.
///
/// The date rides along because the lookup narrows to a single day, which is
/// what keeps opening a voucher cheap however long a company's history is.
String? voucherLink(TransactionLine line) {
  final String? key = line.key;
  if (key == null || key.isEmpty) return null;
  final String on = '${line.date.year.toString().padLeft(4, '0')}-'
      '${line.date.month.toString().padLeft(2, '0')}-'
      '${line.date.day.toString().padLeft(2, '0')}';
  return '${Routes.voucher}?key=${Uri.encodeQueryComponent(key)}&on=$on';
}

/// A sales or purchase register, opened on [period] rather than on the whole
/// year.
///
/// The window rides in the link, like a voucher's date, so the register opens
/// on the period the tapped figure was for and the Reports tab's plain link
/// still opens on the year.
String registerLink(String kind, PeriodSelection period) =>
    '${Routes.register}?kind=$kind&${_periodQuery(period)}';

String salesRegisterLink(PeriodSelection period) => registerLink('sales', period);

/// The day book, opened on [period] and showing only vouchers of [kind].
/// Receipts and payments have no register of their own, so this is where a
/// month of them is read.
String daybookLink(String kind, PeriodSelection period) =>
    '${Routes.daybook}?kind=$kind&${_periodQuery(period)}';

String _periodQuery(PeriodSelection period) =>
    'from=${period.range.fromWire}&to=${period.range.toWire}'
    '&label=${Uri.encodeQueryComponent(period.label)}';

/// The window a register link asks for, or null when it names none -- or names
/// one that does not parse, which opens the ordinary register rather than
/// failing.
PeriodSelection? _openingPeriod(Map<String, String> query) {
  final DateTime? from = DateTime.tryParse(query['from'] ?? '');
  final DateTime? to = DateTime.tryParse(query['to'] ?? '');
  if (from == null || to == null || to.isBefore(from)) return null;
  final DateRange range = DateRange(from, to);
  final String? label = query['label'];
  return PeriodSelection(
    range,
    label == null || label.isEmpty ? formatRangeLabel(range) : label,
  );
}

final GlobalKey<NavigatorState> _rootKey = GlobalKey<NavigatorState>();
final GlobalKey<NavigatorState> _shellKey = GlobalKey<NavigatorState>();

final Provider<GoRouter> routerProvider = Provider<GoRouter>((Ref ref) {
  final _AuthRefresh refresh = _AuthRefresh(ref);
  ref.onDispose(refresh.dispose);

  return GoRouter(
    navigatorKey: _rootKey,
    initialLocation: Routes.splash,
    refreshListenable: refresh,
    // One place decides what an unauthenticated user may see. Per-screen guards
    // are how a screen eventually gets added without one.
    redirect: (BuildContext context, GoRouterState state) {
      final AuthState auth = ref.read(authControllerProvider);
      final String location = state.matchedLocation;
      final bool onAuthScreen = location == Routes.signIn ||
          location == Routes.signUp ||
          location == Routes.forgotPassword;

      if (auth.status == AuthStatus.unknown) {
        return location == Routes.splash ? null : Routes.splash;
      }
      if (location == Routes.terms ||
          location == Routes.privacy ||
          location == Routes.deleteAccount) {
        return null;
      }
      if (!auth.isSignedIn) {
        return onAuthScreen ? null : Routes.signIn;
      }

      // An account still on an admin-issued password gets exactly one screen.
      // Enforced here rather than per-screen for the same reason as the rule
      // above: a guard that has to be remembered is one a new screen ships
      // without, and this one is what stops a colleague's password staying
      // known to whoever set the account up.
      if (auth.user?.mustChangePassword ?? false) {
        return location == Routes.changePassword ? null : Routes.changePassword;
      }

      // Then the mobile number an older account was never asked for. After the
      // password, so a colleague on an admin-issued password secures the
      // account before anything else; and gated here, not per screen, for the
      // same reason as both rules above. For a business still waiting for
      // approval, adding it is what starts the free trial.
      if (auth.user?.needsPhone ?? false) {
        return location == Routes.addPhone ? null : Routes.addPhone;
      }
      if (location == Routes.addPhone) return Routes.dashboard;

      if (onAuthScreen || location == Routes.splash) {
        return Routes.dashboard;
      }
      return null;
    },
    routes: <RouteBase>[
      GoRoute(
        path: Routes.splash,
        builder: (BuildContext context, GoRouterState state) => const _SplashScreen(),
      ),
      GoRoute(
        path: Routes.addPhone,
        builder: (BuildContext context, GoRouterState state) => const AddPhoneScreen(),
      ),
      GoRoute(
        path: Routes.changePassword,
        builder: (BuildContext context, GoRouterState state) =>
            const ChangePasswordScreen(),
      ),
      GoRoute(
        path: Routes.team,
        parentNavigatorKey: _rootKey,
        builder: (BuildContext context, GoRouterState state) => const TeamScreen(),
      ),
      GoRoute(
        path: Routes.signIn,
        builder: (BuildContext context, GoRouterState state) => const SignInScreen(),
      ),
      GoRoute(
        path: Routes.signUp,
        builder: (BuildContext context, GoRouterState state) => const SignUpScreen(),
      ),
      GoRoute(
        path: Routes.forgotPassword,
        builder: (BuildContext context, GoRouterState state) =>
            ForgotPasswordScreen(email: state.extra as String?),
      ),
      GoRoute(
        path: Routes.terms,
        parentNavigatorKey: _rootKey,
        builder: (BuildContext context, GoRouterState state) =>
            const LegalScreen(document: termsOfUse),
      ),
      GoRoute(
        path: Routes.privacy,
        parentNavigatorKey: _rootKey,
        builder: (BuildContext context, GoRouterState state) =>
            const LegalScreen(document: privacyPolicy),
      ),
      GoRoute(
        path: Routes.deleteAccount,
        parentNavigatorKey: _rootKey,
        builder: (BuildContext context, GoRouterState state) =>
            const DeleteAccountScreen(),
      ),
      ShellRoute(
        navigatorKey: _shellKey,
        builder: (BuildContext context, GoRouterState state, Widget child) =>
            HomeShell(location: state.matchedLocation, child: child),
        routes: <RouteBase>[
          GoRoute(
            path: Routes.dashboard,
            pageBuilder: (BuildContext context, GoRouterState state) =>
                const NoTransitionPage<void>(child: DashboardScreen()),
          ),
          GoRoute(
            path: Routes.reports,
            pageBuilder: (BuildContext context, GoRouterState state) =>
                const NoTransitionPage<void>(child: ReportsScreen()),
          ),
          GoRoute(
            path: Routes.summary,
            pageBuilder: (BuildContext context, GoRouterState state) =>
                const NoTransitionPage<void>(child: SummaryScreen()),
          ),
        ],
      ),
      // Over the shell rather than inside it: Profile is reached from the
      // avatar in the app bar, and is left with the back arrow.
      GoRoute(
        path: Routes.settings,
        parentNavigatorKey: _rootKey,
        builder: (BuildContext context, GoRouterState state) => const SettingsScreen(),
      ),
      // Longest first, for the same reason as the outstanding pair below.
      GoRoute(
        path: Routes.topReport,
        parentNavigatorKey: _rootKey,
        builder: (BuildContext context, GoRouterState state) => TopReportScreen(
          reportKey: state.uri.queryParameters['key'] ?? '',
        ),
      ),
      GoRoute(
        path: Routes.topReports,
        parentNavigatorKey: _rootKey,
        builder: (BuildContext context, GoRouterState state) => const TopReportsScreen(),
      ),
      GoRoute(
        path: Routes.monthlySummary,
        parentNavigatorKey: _rootKey,
        builder: (BuildContext context, GoRouterState state) =>
            const MonthlySummaryScreen(),
      ),
      GoRoute(
        path: Routes.pendingEntries,
        parentNavigatorKey: _rootKey,
        builder: (BuildContext context, GoRouterState state) =>
            const PendingEntriesScreen(),
      ),
      GoRoute(
        path: Routes.newEntry,
        parentNavigatorKey: _rootKey,
        builder: (BuildContext context, GoRouterState state) => NewEntryScreen(
          initialKind: entryKindFromWire(state.uri.queryParameters['kind']),
        ),
      ),
      GoRoute(
        path: Routes.daybook,
        parentNavigatorKey: _rootKey,
        builder: (BuildContext context, GoRouterState state) => DaybookScreen(
          kind: state.uri.queryParameters['kind'],
          opening: _openingPeriod(state.uri.queryParameters),
        ),
      ),
      // The longer path is declared first. Both are literal so today's matcher
      // does not care, but the ordering means a later change to either -- a
      // path parameter on `outstanding`, say -- cannot silently swallow this.
      GoRoute(
        path: Routes.partyOutstanding,
        parentNavigatorKey: _rootKey,
        builder: (BuildContext context, GoRouterState state) => PartyOutstandingScreen(
          kind: state.uri.queryParameters['kind'] == 'payable'
              ? OutstandingKind.payable
              : OutstandingKind.receivable,
          party: state.uri.queryParameters['party'] ?? '',
          asOf: DateTime.tryParse(state.uri.queryParameters['on'] ?? ''),
          fromGroup: state.uri.queryParameters['from'] == 'group',
          group: state.uri.queryParameters['group'],
        ),
      ),
      GoRoute(
        path: Routes.groupOutstanding,
        parentNavigatorKey: _rootKey,
        builder: (BuildContext context, GoRouterState state) => GroupOutstandingScreen(
          kind: state.uri.queryParameters['kind'] == 'payable'
              ? OutstandingKind.payable
              : OutstandingKind.receivable,
          group: state.uri.queryParameters['group'],
        ),
      ),
      GoRoute(
        path: Routes.outstanding,
        parentNavigatorKey: _rootKey,
        builder: (BuildContext context, GoRouterState state) => OutstandingScreen(
          kind: state.uri.queryParameters['kind'] == 'payable'
              ? OutstandingKind.payable
              : OutstandingKind.receivable,
        ),
      ),
      GoRoute(
        path: Routes.voucher,
        parentNavigatorKey: _rootKey,
        builder: (BuildContext context, GoRouterState state) => VoucherScreen(
          voucherKey: state.uri.queryParameters['key'] ?? '',
          // The row that was tapped knows the date; the lookup needs it to stay
          // cheap. Falling back to today rather than failing keeps a
          // hand-typed or stale link on a screen that can explain itself.
          on: DateTime.tryParse(state.uri.queryParameters['on'] ?? '') ??
              DateTime.now(),
        ),
      ),
      GoRoute(
        path: Routes.ledgerGroup,
        parentNavigatorKey: _rootKey,
        builder: (BuildContext context, GoRouterState state) => LedgerGroupScreen(
          group: state.uri.queryParameters['group'] ?? '',
        ),
      ),
      GoRoute(
        path: Routes.ledgerStatement,
        parentNavigatorKey: _rootKey,
        builder: (BuildContext context, GoRouterState state) => LedgerStatementScreen(
          ledger: state.uri.queryParameters['ledger'] ?? '',
        ),
      ),
      GoRoute(
        path: Routes.register,
        parentNavigatorKey: _rootKey,
        builder: (BuildContext context, GoRouterState state) => RegisterScreen(
          kind: state.uri.queryParameters['kind'] == 'purchase'
              ? 'purchase'
              : 'sales',
          opening: _openingPeriod(state.uri.queryParameters),
        ),
      ),
      // Declared before `stock` for the same reason the group report is
      // declared before `outstanding`: both are literal today, but a path
      // parameter added to the shorter one later must not swallow this.
      GoRoute(
        path: Routes.stockMovement,
        parentNavigatorKey: _rootKey,
        builder: (BuildContext context, GoRouterState state) => StockItemScreen(
          item: state.uri.queryParameters['item'] ?? '',
        ),
      ),
      GoRoute(
        path: Routes.godownItems,
        parentNavigatorKey: _rootKey,
        builder: (BuildContext context, GoRouterState state) => GodownItemsScreen(
          godown: state.uri.queryParameters['godown'] ?? '',
        ),
      ),
      GoRoute(
        path: Routes.godowns,
        parentNavigatorKey: _rootKey,
        builder: (BuildContext context, GoRouterState state) => const GodownScreen(),
      ),
      GoRoute(
        path: Routes.stock,
        parentNavigatorKey: _rootKey,
        builder: (BuildContext context, GoRouterState state) =>
            StockScreen(only: state.uri.queryParameters['only']),
      ),
      GoRoute(
        path: Routes.ledgers,
        parentNavigatorKey: _rootKey,
        builder: (BuildContext context, GoRouterState state) => const LedgersScreen(),
      ),
      GoRoute(
        path: Routes.slowMoving,
        parentNavigatorKey: _rootKey,
        builder: (BuildContext context, GoRouterState state) => const SlowMovingScreen(),
      ),
      GoRoute(
        path: Routes.companies,
        parentNavigatorKey: _rootKey,
        builder: (BuildContext context, GoRouterState state) =>
            const CompanyPickerScreen(),
      ),
      GoRoute(
        path: Routes.connectors,
        parentNavigatorKey: _rootKey,
        builder: (BuildContext context, GoRouterState state) => const ConnectorsScreen(),
        routes: <RouteBase>[
          GoRoute(
            path: 'new',
            parentNavigatorKey: _rootKey,
            builder: (BuildContext context, GoRouterState state) =>
                const PairConnectorScreen(),
          ),
          GoRoute(
            path: ':connectorId',
            parentNavigatorKey: _rootKey,
            builder: (BuildContext context, GoRouterState state) =>
                ConnectorDetailScreen(
              connectorId: state.pathParameters['connectorId'] ?? '',
            ),
            routes: <RouteBase>[
              GoRoute(
                path: 'link',
                parentNavigatorKey: _rootKey,
                builder: (BuildContext context, GoRouterState state) =>
                    LinkCompanyScreen(
                  connectorId: state.pathParameters['connectorId'] ?? '',
                ),
              ),
            ],
          ),
        ],
      ),
    ],
  );
});

/// Whether an auth change can move `redirect` to a different answer.
///
/// The gates there read the user as well as the status. Saving a phone number
/// or a new password leaves the person signed in -- status unchanged -- so
/// listening to status alone held them on the gate's screen, Continue doing
/// nothing visible, after the server had already accepted the change.
@visibleForTesting
bool routerShouldRefresh(AuthState? previous, AuthState next) =>
    previous?.status != next.status ||
    previous?.user?.needsPhone != next.user?.needsPhone ||
    previous?.user?.mustChangePassword != next.user?.mustChangePassword;

/// Bridges Riverpod's auth state to go_router's imperative refresh.
class _AuthRefresh extends ChangeNotifier {
  _AuthRefresh(Ref ref) {
    _subscription = ref.listen<AuthState>(
      authControllerProvider,
      (AuthState? previous, AuthState next) {
        if (routerShouldRefresh(previous, next)) notifyListeners();
      },
    );
  }

  late final ProviderSubscription<AuthState> _subscription;

  @override
  void dispose() {
    _subscription.close();
    super.dispose();
  }
}

/// The logo alone, white on every skin.
///
/// It continues the native launch screen, which cannot read the skin chosen in
/// Profile, so it matches that screen rather than the theme: same white, same
/// tile, same size (`SPLASH` in `tools/brand/generate.py`). Anything else here
/// -- a title, a spinner, a themed background -- is a visible jump on every
/// cold start, and this is on screen for one async tick.
class _SplashScreen extends StatelessWidget {
  const _SplashScreen();

  @override
  Widget build(BuildContext context) {
    return const Scaffold(
      backgroundColor: Colors.white,
      body: Center(child: BrandMark(size: 96)),
    );
  }
}
