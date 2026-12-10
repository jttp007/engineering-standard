import { useEffect, useRef, useState } from 'react';
import { AccessibilityInfo, type HostInstance, Text, TextInput, type TextInputInstance, View } from 'react-native';
import { ApiError, type Project } from '../api';
import { useApi } from '../ApiContext';
import { Button } from '../Button';
import { styles } from '../styles';
import { type FieldErrors, parseProject } from '../validation';

const FIELDS = [
  { key: 'name', label: 'Project name' },
  { key: 'budget', label: 'Budget in US dollars' },
] as const;

export function NewProjectScreen(props: { onCreated: (project: Project) => void }) {
  const api = useApi();
  const [values, setValues] = useState({ name: '', budget: '' });
  const [errors, setErrors] = useState<FieldErrors>({});
  const [status, setStatus] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  // A ref, not state, so a second tap in the same frame is ignored before React re-renders.
  const inFlight = useRef(false);
  const summaryRef = useRef<HostInstance>(null);
  const budgetRef = useRef<TextInputInstance>(null);
  const controller = useRef<AbortController | null>(null);
  const [summaryVersion, setSummaryVersion] = useState(0);

  // Leaving the screen cancels the request in flight.
  useEffect(() => () => controller.current?.abort(), []);

  // After a failed submission, move the screen reader to the error summary and announce it.
  useEffect(() => {
    if (summaryVersion === 0 || summaryRef.current === null) return;
    AccessibilityInfo.sendAccessibilityEvent(summaryRef.current, 'focus');
  }, [summaryVersion]);

  const errorList = FIELDS.flatMap(({ key, label }) => (errors[key] === undefined ? [] : [`${label}: ${errors[key]}`]));

  function showErrors(next: FieldErrors) {
    setErrors(next);
    setSummaryVersion((version) => version + 1);
  }

  async function submit() {
    if (inFlight.current) return;
    setStatus(null);
    const parsed = parseProject(values);
    if (!parsed.ok) {
      showErrors(parsed.errors);
      return;
    }
    setErrors({});
    inFlight.current = true;
    setPending(true);
    const current = new AbortController();
    controller.current = current;
    try {
      const project = await api.createProject(parsed.data, current.signal);
      if (!current.signal.aborted) props.onCreated(project);
    } catch (error) {
      if (current.signal.aborted) return;
      if (error instanceof ApiError && Object.keys(error.fieldErrors).length > 0) {
        showErrors(error.fieldErrors);
      } else {
        const message = error instanceof ApiError ? error.message : 'Something went wrong.';
        setStatus(message);
        AccessibilityInfo.announceForAccessibility(message);
      }
    } finally {
      inFlight.current = false;
      if (!current.signal.aborted) setPending(false);
    }
  }

  return (
    <View style={styles.screen}>
      <Text accessibilityRole="header" style={styles.heading}>
        New project
      </Text>
      {errorList.length > 0 && (
        <View ref={summaryRef} accessible accessibilityRole="alert" style={styles.summary}>
          <Text style={styles.error}>{errorList.length === 1 ? 'There is a problem' : `There are ${errorList.length} problems`}</Text>
          {errorList.map((line) => (
            <Text key={line} style={styles.error}>
              {line}
            </Text>
          ))}
        </View>
      )}
      {FIELDS.map(({ key, label }) => (
        <View key={key}>
          <Text style={styles.label}>{label}</Text>
          <TextInput
            ref={key === 'budget' ? budgetRef : undefined}
            accessibilityLabel={label}
            // The field's own error is read with it, after the label.
            accessibilityHint={errors[key]}
            value={values[key]}
            onChangeText={(text) => setValues((previous) => ({ ...previous, [key]: text }))}
            keyboardType={key === 'budget' ? 'decimal-pad' : 'default'}
            returnKeyType={key === 'name' ? 'next' : 'done'}
            onSubmitEditing={key === 'name' ? () => budgetRef.current?.focus() : () => void submit()}
            autoCorrect={false}
            editable={!pending}
            style={[styles.input, errors[key] === undefined ? null : styles.inputInvalid]}
          />
          {errors[key] !== undefined && (
            <Text importantForAccessibility="no" accessibilityElementsHidden style={styles.error}>
              {errors[key]}
            </Text>
          )}
        </View>
      ))}
      {status !== null && (
        <Text accessibilityRole="alert" style={styles.error}>
          {status}
        </Text>
      )}
      <Button label={pending ? 'Creating…' : 'Create project'} onPress={() => void submit()} disabled={pending} busy={pending} />
    </View>
  );
}
