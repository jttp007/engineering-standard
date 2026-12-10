import { StyleSheet } from 'react-native';

// 44 points is Apple's minimum touch target and close to Android's 48 dp; tests check buttons meet it.
export const MIN_TOUCH_TARGET = 44;

export const styles = StyleSheet.create({
  screen: { flex: 1, padding: 16, gap: 12 },
  heading: { fontSize: 24, fontWeight: '600', color: '#111111' },
  text: { fontSize: 16, color: '#111111' },
  error: { fontSize: 16, color: '#a40000' },
  label: { fontSize: 16, fontWeight: '600', color: '#111111' },
  input: { minHeight: MIN_TOUCH_TARGET, borderWidth: 1, borderColor: '#555555', borderRadius: 4, paddingHorizontal: 8, fontSize: 16, color: '#111111' },
  inputInvalid: { borderColor: '#a40000', borderWidth: 2 },
  button: { minHeight: MIN_TOUCH_TARGET, minWidth: MIN_TOUCH_TARGET, justifyContent: 'center', alignItems: 'center', paddingHorizontal: 16, borderRadius: 4, backgroundColor: '#0b57d0' },
  buttonDisabled: { backgroundColor: '#5f6368' },
  buttonText: { fontSize: 16, fontWeight: '600', color: '#ffffff' },
  row: { minHeight: MIN_TOUCH_TARGET, paddingVertical: 8, borderBottomWidth: 1, borderBottomColor: '#dddddd' },
  summary: { borderWidth: 2, borderColor: '#a40000', padding: 12, gap: 4 },
});
