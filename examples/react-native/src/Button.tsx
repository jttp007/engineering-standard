import { Pressable, Text } from 'react-native';
import { styles } from './styles';

// A real button for every action: role, label from its text, disabled and busy states exposed to
// TalkBack and VoiceOver, and a touch target of at least 44 by 44 points.
export function Button(props: { label: string; onPress: () => void; disabled?: boolean; busy?: boolean }) {
  const { label, onPress, disabled = false, busy = false } = props;
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityState={{ disabled, busy }}
      disabled={disabled}
      onPress={onPress}
      style={[styles.button, disabled ? styles.buttonDisabled : null]}
    >
      <Text style={styles.buttonText}>{label}</Text>
    </Pressable>
  );
}
