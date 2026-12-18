import React, { useState } from "react";
import {
  Box,
  VStack,
  HStack,
  Text,
  IconButton,
  Button,
  DialogRoot as Dialog,
  DialogBackdrop,
  DialogPositioner,
  DialogContent,
  DialogHeader,
  DialogBody,
  DialogFooter,
  DialogCloseTrigger,
  Portal,
  Input,
  Textarea,
  Separator,
  Flex,
  Circle,
} from "@chakra-ui/react";
import { motion } from "framer-motion";
import AIEnhancedTextarea from "../AIEnhancedTextarea";
import { Plus, Edit2, GraduationCap, Trash2, MapPin, Calendar, School } from "lucide-react";
import api from "../../api";
import { formatDate } from "../../utils/dateUtils";

const MotionBox = motion.create(Box);

const EducationSection = ({ user, onUpdate }) => {
  const [isDialogOpen, setIsDialogOpen] = useState(false);
  const [editingItem, setEditingItem] = useState(null);
  const [loading, setLoading] = useState(false);

  const [formData, setFormData] = useState({
    school: "",
    degree: "",
    field_of_study: "",
    start_date: "",
    end_date: "",
    description: "",
  });
  const [error, setError] = useState("");

  const handleOpen = (item = null) => {
    if (item) {
      setEditingItem(item);
      setFormData({
        school: item.school,
        degree: item.degree || "",
        field_of_study: item.field_of_study || "",
        start_date: item.start_date,
        end_date: item.end_date || "",
        description: item.description || "",
      });
    } else {
      setEditingItem(null);
      setFormData({
        school: "",
        degree: "",
        field_of_study: "",
        start_date: "",
        end_date: "",
        description: "",
      });
    }
    setError("");
    setIsDialogOpen(true);
  };

  const handleChange = (e) => {
    setFormData({ ...formData, [e.target.name]: e.target.value });
  };

  const handleSubmit = async () => {
    setError("");
    if (!formData.school?.trim() || !formData.degree?.trim() || !formData.field_of_study?.trim() || !formData.start_date || !formData.end_date) {
      setError("Please fill in all mandatory fields (Institution, Degree, Field of Study, Start Date, and End Date).");
      return;
    }
    setLoading(true);
    try {
      if (editingItem) {
        await api.patch(`education/${editingItem.id}/`, formData);
      } else {
        await api.post("education/", formData);
      }
      onUpdate();
      setIsDialogOpen(false);
    } catch (err) {
      console.error(err);
      setError("Failed to save education details. Please check inputs and try again.");
    } finally {
      setLoading(false);
    }
  };

  const handleDelete = async (id) => {
    if (!window.confirm("Are you sure you want to delete this education entry?")) return;
    try {
      await api.delete(`education/${id}/`);
      onUpdate();
    } catch (err) {
      console.error(err);
    }
  };

  return (
    <Box className="glass-card" p={{ base: 5, md: 6 }}>
      <Flex justify="space-between" align="center" mb={6}>
        <HStack gap={3}>
          <Circle size="32px" bg="purple.500/10" color="purple.400">
            <GraduationCap size={16} />
          </Circle>
          <Text fontSize="md" fontWeight="black" color="var(--color-text-primary)" letterSpacing="tight" fontFamily="var(--font-heading)">
            ACADEMIC FOUNDATION
          </Text>
        </HStack>
        <IconButton
          aria-label="Add education"
          variant="ghost"
          color="var(--color-text-muted)"
          _hover={{ color: "purple.400", bg: "purple.400/10" }}
          onClick={() => handleOpen()}
          borderRadius="md"
          size="sm"
        >
          <Plus size={16} />
        </IconButton>
      </Flex>

      <VStack align="stretch" gap={6}>
        {user?.profile?.educations?.length > 0 ? (
          user.profile.educations.map((edu, index) => (
            <MotionBox 
              key={edu.id}
              initial={{ opacity: 0, x: -10 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ delay: index * 0.1 }}
            >
              <Flex justify="space-between" align="start">
                <HStack align="start" gap={4} flex={1}>
                  <VStack align="start" gap={1}>
                    <Text fontSize="md" fontWeight="bold" color="var(--color-text-primary)" lineHeight="1.2">
                      {edu.school}
                    </Text>
                    <Text color="purple.400" fontWeight="bold" fontSize="10px" letterSpacing="widest">
                      {edu.degree.toUpperCase()}{edu.field_of_study ? ` IN ${edu.field_of_study.toUpperCase()}` : ""}
                    </Text>
                    
                    <HStack color="var(--color-text-muted)" fontSize="10px" fontWeight="medium" mt={0.5}>
                      <Calendar size={10} />
                      <Text>{formatDate(edu.start_date)} — {edu.end_date ? formatDate(edu.end_date) : "PRESENT"}</Text>
                    </HStack>

                    {edu.description && (
                      <Text mt={2} color="var(--color-text-secondary)" fontSize="xs" lineHeight="relaxed" borderLeft="2px solid" borderColor="var(--color-card-border)" pl={3}>
                        {edu.description}
                      </Text>
                    )}
                  </VStack>
                </HStack>
                
                <HStack gap={2}>
                  <IconButton
                    aria-label="Edit education"
                    size="sm"
                    variant="ghost"
                    color="var(--color-text-muted)"
                    _hover={{ color: "var(--color-text-primary)", bg: "var(--color-card-hover-bg)" }}
                    onClick={() => handleOpen(edu)}
                    borderRadius="md"
                  >
                    <Edit2 size={16} />
                  </IconButton>
                  <IconButton
                    aria-label="Delete education"
                    size="sm"
                    variant="ghost"
                    color="var(--color-text-muted)"
                    _hover={{ color: "var(--color-accent)", bg: "rgba(var(--color-accent-rgb), 0.1)" }}
                    onClick={() => handleDelete(edu.id)}
                    borderRadius="md"
                  >
                    <Trash2 size={16} />
                  </IconButton>
                </HStack>
              </Flex>
              {index < user.profile.educations.length - 1 && (
                <Separator mt={8} borderColor="var(--color-card-border)" />
              )}
            </MotionBox>
          ))
        ) : (
          <Flex direction="column" align="center" py={10} gap={4}>
            <GraduationCap size={40} color="var(--color-text-muted)" style={{ opacity: 0.15 }} />
            <Text color="var(--color-text-muted)" fontSize="sm" fontWeight="medium">Add your educational milestones...</Text>
          </Flex>
        )}
      </VStack>

      <Dialog open={isDialogOpen} onOpenChange={(e) => setIsDialogOpen(e.open)} size="md">
        <Portal>
          <DialogBackdrop bg="blackAlpha.900" backdropFilter="blur(10px)" zIndex={99999} />
          <DialogPositioner display="flex" alignItems="center" justifyContent="center" zIndex={100000}>
            <DialogContent
              as="form"
              onSubmit={(e) => {
                e.preventDefault();
                handleSubmit();
              }}
              bg="var(--color-primary)"
              border="1px solid"
              borderColor="whiteAlpha.300"
              borderRadius="2xl"
              maxW="550px"
              maxH="90vh"
              m="auto"
              display="flex"
              flexDirection="column"
              overflow="hidden"
            >
              <DialogHeader color="white" py={6} px={8} borderBottom="1px solid" borderColor="whiteAlpha.100">
                {editingItem ? "Refine Education" : "Add New Academic Milestone"}
              </DialogHeader>
              <DialogCloseTrigger color="whiteAlpha.600" top={6} right={6} />
              <DialogBody p={8} overflowY="auto" flex="1">
                <VStack gap={6}>
                  {error && (
                    <Text color="red.400" fontSize="xs" fontWeight="bold">
                      {error}
                    </Text>
                  )}
                  <Box w="full">
                    <Text mb={2} color="whiteAlpha.500" fontSize="xs" fontWeight="bold" letterSpacing="widest">INSTITUTION *</Text>
                    <Input name="school" value={formData.school} onChange={handleChange} placeholder="Ex: Stanford University" bg="whiteAlpha.50" border="1px solid" borderColor="whiteAlpha.200" color="white" required />
                  </Box>
                  <HStack w="full" gap={6}>
                    <Box flex="1">
                      <Text mb={2} color="whiteAlpha.500" fontSize="xs" fontWeight="bold" letterSpacing="widest">DEGREE *</Text>
                      <Input name="degree" value={formData.degree} onChange={handleChange} placeholder="Ex: Master of Science" bg="whiteAlpha.50" border="1px solid" borderColor="whiteAlpha.200" color="white" required />
                    </Box>
                    <Box flex="1">
                      <Text mb={2} color="whiteAlpha.500" fontSize="xs" fontWeight="bold" letterSpacing="widest">FIELD OF STUDY *</Text>
                      <Input name="field_of_study" value={formData.field_of_study} onChange={handleChange} placeholder="Ex: Computer Science" bg="whiteAlpha.50" border="1px solid" borderColor="whiteAlpha.200" color="white" required />
                    </Box>
                  </HStack>
                  <HStack w="full" gap={6}>
                    <Box flex="1">
                      <Text mb={2} color="whiteAlpha.500" fontSize="xs" fontWeight="bold" letterSpacing="widest">START DATE *</Text>
                      <Input name="start_date" type="date" value={formData.start_date} onChange={handleChange} bg="whiteAlpha.50" border="1px solid" borderColor="whiteAlpha.200" color="white" required />
                    </Box>
                    <Box flex="1">
                      <Text mb={2} color="whiteAlpha.500" fontSize="xs" fontWeight="bold" letterSpacing="widest">END DATE (OR EXPECTED) *</Text>
                      <Input name="end_date" type="date" value={formData.end_date} onChange={handleChange} bg="whiteAlpha.50" border="1px solid" borderColor="whiteAlpha.200" color="white" required />
                    </Box>
                  </HStack>
                  <Box w="full">
                    <AIEnhancedTextarea
                      label="ACTIVITIES & SOCIETIES"
                      labelStyle={{ mb: 2, color: "whiteAlpha.500", fontSize: "xs", fontWeight: "bold", letterSpacing: "widest" }}
                      value={formData.description}
                      onChange={(val) => setFormData((prev) => ({ ...prev, description: val }))}
                      rows={5}
                      textareaStyle={{
                        minHeight: "150px",
                        background: "rgba(255,255,255,0.04)",
                        border: "1px solid rgba(255,255,255,0.16)",
                        color: "var(--color-text-primary)",
                        borderRadius: "8px",
                      }}
                      placeholder="Outline your academic achievements..."
                    />
                  </Box>
                </VStack>
              </DialogBody>
              <DialogFooter p={8} bg="whiteAlpha.50">
                <Button type="submit" bg="var(--color-accent)" color="white" w="full" size="lg" isLoading={loading}>
                  {editingItem ? "Update Education" : "Add Education"}
                </Button>
              </DialogFooter>
            </DialogContent>
          </DialogPositioner>
        </Portal>
      </Dialog>
    </Box>
  );
};

export default EducationSection;
